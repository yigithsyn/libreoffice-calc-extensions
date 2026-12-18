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


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False))


def datasets(file):
    result = []
    def visit(name, obj):
        if isinstance(obj, h5py.Dataset):
            result.append({"path": "/" + name, "shape": obj.shape, "dtype": str(obj.dtype)})
    file.visititems(visit)
    return result


def export(file, path):
    dataset = file[path]
    if not isinstance(dataset, h5py.Dataset):
        raise ValueError("Secilen nesne bir veri kumesi degil.")
    if dataset.shape is None:
        raise ValueError("Bos HDF5 dataspace aktarilamaz.")
    if dataset.size + 1 > MAX_ROWS:
        raise ValueError("Veri kumesi Calc satir sinirini asiyor.")
    scales = []
    headers = []
    for i, dimension in enumerate(dataset.dims):
        label = dimension.label or "axis_" + str(i)
        headers.append(label + " [index]")
        attached = list(dimension.values())
        scale = attached[0] if attached else None
        if scale is not None and (scale.ndim != 1 or len(scale) != dataset.shape[i]):
            raise ValueError("Boyut ekseni veri kumesiyle uyusmuyor: " + label)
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
    emit({"type": "header", "values": headers})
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
            emit({"type": "data", "values": row})
    emit({"type": "attributes_header", "values": ["Object", "Attribute", "Value"]})
    count = 0
    def attributes(name, obj):
        nonlocal count
        for key in obj.attrs:
            count += 1
            if count + 1 > MAX_ROWS:
                raise ValueError("Oznitelikler Calc satir sinirini asiyor.")
            emit({"type": "attribute", "values": ["/" + name if name else "/", key, cell(obj.attrs[key], file)]})
    attributes("", file)
    file.visititems(attributes)


def main():
    if len(sys.argv) not in (3, 4):
        raise ValueError("Kullanim: hdf_worker.py list dosya | export dosya veri_kumesi")
    with h5py.File(sys.argv[2], "r") as file:
        if sys.argv[1] == "list" and len(sys.argv) == 3:
            emit(datasets(file))
        elif sys.argv[1] == "export" and len(sys.argv) == 4:
            export(file, sys.argv[3])
        else:
            raise ValueError("Gecersiz islem.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
