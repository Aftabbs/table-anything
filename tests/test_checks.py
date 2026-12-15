from conftest import make_table

from table_anything.checks import run_checks, split_misreads

NUMBERS = [[f"item {i}", str(100 + i)] for i in range(12)]


def reasons(table):
    return [(f.row, f.check, f.reason) for f in run_checks(table)]


def test_reports_a_short_row():
    table = make_table(["name", "qty"], NUMBERS)
    table.rows[2].short_by = 1
    assert (3, "cell-count", "row has 1 cells, header has 2") in reasons(table)


def test_reports_text_in_a_number_column():
    table = make_table(["name", "qty"], [*NUMBERS, ["bad", "1O5"]])
    assert reasons(table) == [(13, "type", "expected a number in 'qty', got '1O5'")]


def test_reports_an_empty_value_in_a_full_column():
    table = make_table(["name", "qty"], [*NUMBERS, ["gap", ""]])
    expected = "'qty' is empty, though the column is almost always filled"
    assert reasons(table) == [(13, "empty", expected)]


def test_reports_a_duplicate_row():
    table = make_table(["name", "qty"], [*NUMBERS, NUMBERS[0]])
    assert reasons(table) == [(13, "duplicate", "same values as row 1")]


def test_reports_a_far_outlier():
    table = make_table(["name", "qty"], [*NUMBERS, ["big", "90000"]])
    expected = "value 90000 in 'qty' is far from the median of 106"
    assert reasons(table) == [(13, "outlier", expected)]


def test_row_total_ignores_a_number_column_that_is_not_part_of_the_sum():
    rows = [[f"r{i}", str(500 + i), "10", "5", "15"] for i in range(10)]
    rows[4][4] = "99"
    table = make_table(["name", "km", "base", "extra", "total"], rows)
    assert (5, "row-total", "'total' says 99, the columns add to 15") in reasons(table)


def test_column_total_allows_sub_totals_and_a_grand_total():
    rows = [["a", "1"], ["b", "2"], ["Sub total", "3"], ["c", "4"], ["Grand Total", "7"]]
    assert reasons(make_table(["name", "qty"], rows)) == []


def test_reports_a_wrong_column_total():
    table = make_table(["name", "qty"], [["a", "1"], ["b", "2"], ["Total", "4"]])
    assert reasons(table) == [(3, "column-total", "'qty' says 4, the rows above add to 3")]


def test_a_check_failing_on_most_rows_becomes_one_warning():
    table = make_table(["name", "qty"], NUMBERS)
    for row in table.rows:
        row.short_by = 1
    flags, warnings = split_misreads(table, run_checks(table))
    assert flags == []
    assert "cell-count check failed on 12 of 12 rows" in warnings[0]
