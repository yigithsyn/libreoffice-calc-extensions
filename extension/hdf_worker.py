"""HDF5 reader run by an external Python with h5py installed."""
import json
import math
import sys

import h5py
import numpy as np

MAX_ROWS = 1_048_576
MAX_COLUMNS = 16_384
MAX_CELL = 32_767
SAFE_INTEGER = 2 ** 53


def text(value, file):
    if isinstance(value, h5py.RegionReference):
        raise ValueError("Bolge referanslari desteklenmiyor.")
    if isinstance(value, h5py.Reference):
        return file[value].name if value else "(null reference)"
    if isinstance(value, np.ndarray):
        if value.ndim == 0:
            return text(value.item(), file)
        return [text(item, file) for item in value]
    if isinstance(value, np.void) and value.dtype.names:
        return {name: text(value[name], file) for name in value.dtype.names}
    if isinstance(value, np.generic):
        return text(value.item(), file)
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8")
        except UnicodeDecodeError:
            return "hex:" + value.hex()
    if isinstance(value, complex):
        return {"real": text(value.real, file), "imag": text(value.imag, file)}
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise ValueError("Desteklenmeyen HDF5 degeri: " + type(value).__name__)


def cell(value, file):
    value = text(value, file)
    if isinstance(value, (list, dict)) or value is None:
        value = json.dumps(value, ensure_ascii=False)
    elif isinstance(value, bool):
        value = str(value)
    elif isinstance(value, int) and abs(value) > SAFE_INTEGER:
        value = str(value)
    if isinstance(value, str) and len(value.encode("utf-16-le")) // 2 > MAX_CELL:
        raise ValueError("Bir deger Calc hucre uzunlugu sinirini asiyor.")
    return value


def emit(value, output=None):
    line = json.dumps(value, ensure_ascii=False, allow_nan=False)
    if output is None:
        print(line)
    else:
        output.write(line + "\n")


def datasets(file):
    result = []

    def visit(name, obj):
        if isinstance(obj, h5py.Dataset):
            result.append({"path": "/" + name, "shape": obj.shape, "dtype": str(obj.dtype)})

    file.visititems(visit)
    return result


def axis_info(dataset, index):
    dimension = dataset.dims[index]
    label = dimension.label or "axis_" + str(index)
    attached = list(dimension.values())
    scale = attached[0] if attached else None
    if scale is not None and (scale.ndim != 1 or len(scale) != dataset.shape[index]):
        raise ValueError("Boyut ekseni veri kumesiyle uyusmuyor: " + label)
    return label, scale


def export_attributes(file, output):
    emit({"type": "attributes_header", "values": ["Object", "Attribute", "Value"]}, output)
    count = 0

    def attributes(name, obj):
        nonlocal count
        for key in obj.attrs:
            count += 1
            if count + 1 > MAX_ROWS:
                raise ValueError("Oznitelikler Calc satir sinirini asiyor.")
            emit(
                {"type": "attribute", "values": ["/" + name if name else "/", key, cell(obj.attrs[key], file)]},
                output,
            )

    attributes("", file)
    file.visititems(attributes)


def export(file, path, output=None):
    dataset = file[path]
    if not isinstance(dataset, h5py.Dataset):
        raise ValueError("Secilen nesne bir veri kumesi degil.")
    if dataset.shape is None:
        raise ValueError("Bos HDF5 dataspace aktarilamaz.")
    if dataset.size + 1 > MAX_ROWS:
        raise ValueError("Veri kumesi Calc satir sinirini asiyor.")
    scales = []
    headers = []
    for i in range(dataset.ndim):
        label, scale = axis_info(dataset, i)
        headers.append(label + " [index]")
        scales.append(scale[:] if scale is not None else None)
        if scale is not None:
            headers.append(label)
    fields = dataset.dtype.names
    if fields:
        headers.extend(fields)
    elif dataset.dtype.kind == "c":
        headers.extend(("real", "imag"))
    else:
        headers.append("value")
    if len(headers) > MAX_COLUMNS:
        raise ValueError("Veri kumesi Calc sutun sinirini asiyor.")
    emit({"type": "header", "values": headers}, output)
    # Read along the first axis to avoid loading the entire dataset into memory.
    slices = [((), dataset[()])] if dataset.ndim == 0 else (
        ((i,), dataset[i]) for i in range(dataset.shape[0])
    )
    for prefix, block in slices:
        for suffix in np.ndindex(dataset.shape[1:] if dataset.ndim else ()):
            index = prefix + suffix
            value = block[suffix] if suffix else block
            row = []
            for i, position in enumerate(index):
                row.append(position)
                if scales[i] is not None:
                    row.append(cell(scales[i][position], file))
            if fields:
                row.extend(cell(value[name], file) for name in fields)
            elif dataset.dtype.kind == "c":
                row.extend((cell(value.real, file), cell(value.imag, file)))
            else:
                row.append(cell(value, file))
            emit({"type": "data", "values": row}, output)
    export_attributes(file, output)


def export_by_frequency(file, path, output):
    dataset = file[path]
    if not isinstance(dataset, h5py.Dataset):
        raise ValueError("Secilen nesne bir veri kumesi degil.")
    if dataset.shape is None or dataset.ndim == 0:
        raise ValueError("Frekans dilimleme icin boyutlu bir veri kumesi gerekir.")

    axes = [axis_info(dataset, index) for index in range(dataset.ndim)]
    frequency_axes = [
        index for index, (label, scale) in enumerate(axes)
        if label.strip().casefold() == "frequency"
        or (scale is not None and scale.name.rsplit("/", 1)[-1].casefold() == "frequency")
    ]
    if len(frequency_axes) != 1:
        raise ValueError("Veri kumesinde tek bir Frequency boyutu bulunmalidir.")
    frequency_axis = frequency_axes[0]
    frequency_scale = axes[frequency_axis][1]
    if frequency_scale is None:
        raise ValueError("Frequency boyutu icin frekans ekseni verisi bulunamadi.")
    if dataset.shape[frequency_axis] == 0:
        raise ValueError("Frekans ekseni bos.")

    data_axes = [index for index in range(dataset.ndim) if index != frequency_axis]
    rows_per_frequency = dataset.size // dataset.shape[frequency_axis]
    if rows_per_frequency + 1 > MAX_ROWS:
        raise ValueError("Bir frekans dilimi Calc satir sinirini asiyor.")

    headers = []
    scales = {}
    for index in data_axes:
        label, scale = axes[index]
        scales[index] = scale[:] if scale is not None else None
        if scale is not None:
            headers.append(label)
    fields = dataset.dtype.names
    if fields:
        headers.extend(fields)
    elif dataset.dtype.kind == "c":
        headers.extend(("real", "imag"))
    else:
        headers.append("value")
    if len(headers) > MAX_COLUMNS:
        raise ValueError("Veri kumesi Calc sutun sinirini asiyor.")

    chunk_axis = data_axes[0] if data_axes else None
    suffix_axes = data_axes[1:] if chunk_axis is not None else []
    suffix_shape = tuple(dataset.shape[index] for index in suffix_axes)
    for frequency_index in range(dataset.shape[frequency_axis]):
        frequency_value = frequency_scale[frequency_index]
        if isinstance(frequency_value, np.generic):
            frequency_value = frequency_value.item()
        if isinstance(frequency_value, bool) or not isinstance(frequency_value, (int, float)):
            raise ValueError("Frequency ekseni sayisal degerlerden olusmalidir.")
        emit(
            {
                "type": "frequency_header",
                "frequency": float(frequency_value) / 1_000_000_000,
                "values": headers,
            },
            output,
        )
        chunk_count = dataset.shape[chunk_axis] if chunk_axis is not None else 1
        for chunk_index in range(chunk_count):
            selection = [slice(None)] * dataset.ndim
            selection[frequency_axis] = frequency_index
            if chunk_axis is not None:
                selection[chunk_axis] = chunk_index
            block = dataset[tuple(selection)]
            for suffix in np.ndindex(suffix_shape):
                positions = {}
                if chunk_axis is not None:
                    positions[chunk_axis] = chunk_index
                positions[frequency_axis] = frequency_index
                positions.update(zip(suffix_axes, suffix))
                value = block[suffix] if suffix else block
                row = []
                for index in data_axes:
                    position = positions[index]
                    if scales[index] is not None:
                        row.append(cell(scales[index][position], file))
                if fields:
                    row.extend(cell(value[name], file) for name in fields)
                elif dataset.dtype.kind == "c":
                    row.extend((cell(value.real, file), cell(value.imag, file)))
                else:
                    row.append(cell(value, file))
                emit({"type": "data", "values": row}, output)
    export_attributes(file, output)


def list_datasets(path):
    with h5py.File(path, "r") as file:
        return datasets(file)


def export_path(file_path, dataset_path, output):
    with h5py.File(file_path, "r") as file:
        export(file, dataset_path, output)


def export_by_frequency_path(file_path, dataset_path, output):
    with h5py.File(file_path, "r") as file:
        export_by_frequency(file, dataset_path, output)


def main():
    if len(sys.argv) not in (3, 4):
        raise ValueError(
            "Kullanim: hdf_worker.py list dosya | export dosya veri_kumesi | "
            "frequency_export dosya veri_kumesi"
        )
    with h5py.File(sys.argv[2], "r") as file:
        if sys.argv[1] == "list" and len(sys.argv) == 3:
            emit(datasets(file))
        elif sys.argv[1] == "export" and len(sys.argv) == 4:
            export(file, sys.argv[3])
        elif sys.argv[1] == "frequency_export" and len(sys.argv) == 4:
            export_by_frequency(file, sys.argv[3], sys.stdout)
        else:
            raise ValueError("Gecersiz islem.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
