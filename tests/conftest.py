import pytest
from make_samples import budget, fares, stock

from table_anything.model import Row, Table


@pytest.fixture(scope="session")
def samples(tmp_path_factory):
    folder = tmp_path_factory.mktemp("samples")
    for make in (fares, budget, stock):
        make(folder)
    return folder


def make_table(header, rows):
    built = [
        Row(cells=list(cells), page=1, bbox=(0, 0, 1, 1), number=n)
        for n, cells in enumerate(rows, start=1)
    ]
    return Table(header=list(header), rows=built)
