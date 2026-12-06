import os
import tempfile
from app.importer import preview_columns, read_table


SAMPLE = (
    "Name,Mobile,Shop,City,Product,Last Buy\n"
    "Ravi Traders,9847012345,Electronics,Kochi,CCTV Kit,2024-02-01\n"
    "Anil Stores,098765 43210,Grocery,Kozhikode,Billing SW,2023-12-15\n"
)


def _write_csv():
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(SAMPLE)
    return path


def test_read_table_and_preview():
    path = _write_csv()
    try:
        df = read_table(path)
        assert list(df.columns) == ["Name", "Mobile", "Shop", "City", "Product", "Last Buy"]
        info = preview_columns(path)
        assert info["rows"] == 2
        assert "Mobile" in info["columns"]
        assert len(info["sample"]) == 2
    finally:
        os.remove(path)
