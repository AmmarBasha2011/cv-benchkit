"""Unit tests for the ``cv-benchkit lint`` subcommand."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from cv_benchkit.cli import main

RULES = (
    "out_of_bounds",
    "duplicate_annotations",
    "unused_categories",
    "unannotated_images",
    "degenerate_boxes",
)


def _image(image_id: int = 1, name: str = "a.jpg") -> dict[str, Any]:
    return {"id": image_id, "file_name": name, "width": 100, "height": 100}


def _ann(
    ann_id: int,
    bbox: tuple[float, float, float, float] = (10.0, 10.0, 20.0, 20.0),
    image_id: int = 1,
    category_id: int = 0,
) -> dict[str, Any]:
    return {
        "id": ann_id,
        "image_id": image_id,
        "category_id": category_id,
        "bbox": list(bbox),
        "area": max(bbox[2], 0.0) * max(bbox[3], 0.0),
        "iscrowd": 0,
    }


def _write_coco(
    tmp_path: Path,
    images: list[dict[str, Any]] | None = None,
    annotations: list[dict[str, Any]] | None = None,
    categories: list[dict[str, Any]] | None = None,
) -> Path:
    data = {
        "images": [_image()] if images is None else images,
        "annotations": [_ann(1)] if annotations is None else annotations,
        "categories": [{"id": 0, "name": "dog"}] if categories is None else categories,
    }
    path = tmp_path / "coco.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _lint_json(path: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> dict[str, Any]:
    exit_code = main(["lint", str(path), "--json", *extra])
    assert exit_code in (0, 1)
    report: dict[str, Any] = json.loads(capsys.readouterr().out)
    return report


class TestLintClean:
    def test_clean_dataset_text(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["lint", str(_write_coco(tmp_path))]) == 0
        assert "No issues found." in capsys.readouterr().out

    def test_clean_dataset_json(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        report = _lint_json(_write_coco(tmp_path), capsys)
        assert report["summary"] == dict.fromkeys(("total_issues", *RULES), 0)
        assert report["issues"] == {rule: [] for rule in RULES}

    def test_box_touching_image_edge_is_in_bounds(self, tmp_path: Path) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (0.0, 0.0, 100.0, 100.0))])
        assert main(["lint", str(path), "--strict"]) == 0


class TestLintOutOfBounds:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        annotations = [
            _ann(1, (-5.0, 10.0, 20.0, 20.0)),
            _ann(2, (10.0, -1.0, 20.0, 20.0)),
            _ann(3, (90.0, 10.0, 20.0, 20.0)),
            _ann(4, (10.0, 90.0, 20.0, 20.0)),
            _ann(5, (10.0, 10.0, 20.0, 20.0)),
        ]
        return _write_coco(tmp_path, annotations=annotations)

    def test_detected_in_text(self, path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["lint", str(path)]) == 0
        out = capsys.readouterr().out
        assert "Out-of-bounds boxes (4)" in out
        assert "annotation 1 " in out
        assert "annotation 4 " in out
        assert "annotation 5 " not in out
        assert "Found 4 issue(s)." in out

    def test_detected_in_json(self, path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        report = _lint_json(path, capsys)
        assert [i["annotation_id"] for i in report["issues"]["out_of_bounds"]] == [1, 2, 3, 4]
        assert report["issues"]["out_of_bounds"][0]["image_size"] == [100, 100]
        assert report["summary"]["out_of_bounds"] == 4
        assert report["summary"]["total_issues"] == 4

    def test_unknown_image_id_is_skipped(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (500.0, 500.0, 20.0, 20.0), image_id=99)])
        report = _lint_json(path, capsys)
        assert report["issues"]["out_of_bounds"] == []


class TestLintDuplicates:
    def test_duplicates_grouped(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        annotations = [
            _ann(1),
            _ann(2),
            _ann(3),
            _ann(4, (30.0, 30.0, 10.0, 10.0)),
            _ann(5, category_id=1),
        ]
        categories = [{"id": 0, "name": "dog"}, {"id": 1, "name": "cat"}]
        path = _write_coco(tmp_path, annotations=annotations, categories=categories)
        report = _lint_json(path, capsys)
        groups = report["issues"]["duplicate_annotations"]
        assert len(groups) == 1
        assert groups[0]["annotation_ids"] == [1, 2, 3]
        assert groups[0]["image_id"] == 1
        assert groups[0]["category_id"] == 0
        assert report["summary"]["duplicate_annotations"] == 1

    def test_duplicates_in_text(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1), _ann(2)])
        assert main(["lint", str(path)]) == 0
        out = capsys.readouterr().out
        assert "Duplicate annotations (1)" in out
        assert "[1, 2]" in out


class TestLintUnused:
    def test_unused_categories_and_unannotated_images(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _write_coco(
            tmp_path,
            images=[_image(1, "a.jpg"), _image(2, "b.jpg")],
            annotations=[_ann(1)],
            categories=[{"id": 0, "name": "dog"}, {"id": 5, "name": "cat"}],
        )
        report = _lint_json(path, capsys)
        assert report["issues"]["unused_categories"] == [{"id": 5, "name": "cat"}]
        assert report["issues"]["unannotated_images"] == [{"id": 2, "file_name": "b.jpg"}]
        assert report["summary"]["total_issues"] == 2

    def test_unused_and_unannotated_in_text(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _write_coco(
            tmp_path,
            images=[_image(1), _image(2, "b.jpg")],
            categories=[{"id": 0, "name": "dog"}, {"id": 5, "name": "cat"}],
        )
        assert main(["lint", str(path)]) == 0
        out = capsys.readouterr().out
        assert "Unused categories (1)" in out
        assert "category 5 (cat)" in out
        assert "Unannotated images (1)" in out
        assert "image 2 (b.jpg)" in out


class TestLintDegenerate:
    def test_zero_and_negative_sizes(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        annotations = [
            _ann(1, (10.0, 10.0, 0.0, 20.0)),
            _ann(2, (10.0, 10.0, 20.0, -5.0)),
            _ann(3),
        ]
        report = _lint_json(_write_coco(tmp_path, annotations=annotations), capsys)
        assert [i["annotation_id"] for i in report["issues"]["degenerate_boxes"]] == [1, 2]
        assert report["summary"]["degenerate_boxes"] == 2

    def test_box_reported_under_every_rule(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (-5.0, 10.0, 0.0, 20.0))])
        report = _lint_json(path, capsys)
        assert report["summary"]["out_of_bounds"] == 1
        assert report["summary"]["degenerate_boxes"] == 1
        assert report["summary"]["total_issues"] == 2


class TestLintStrict:
    def test_strict_exits_one_with_issues(self, tmp_path: Path) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (90.0, 90.0, 20.0, 20.0))])
        assert main(["lint", str(path), "--strict"]) == 1

    def test_strict_exits_one_with_issues_json(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (90.0, 90.0, 20.0, 20.0))])
        report = _lint_json(path, capsys, "--strict")
        assert report["summary"]["total_issues"] == 1

    def test_strict_exits_zero_when_clean(self, tmp_path: Path) -> None:
        assert main(["lint", str(_write_coco(tmp_path)), "--strict"]) == 0

    def test_issues_without_strict_exit_zero(self, tmp_path: Path) -> None:
        path = _write_coco(tmp_path, annotations=[_ann(1, (90.0, 90.0, 20.0, 20.0))])
        assert main(["lint", str(path)]) == 0


class TestLintErrors:
    def test_missing_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        missing = tmp_path / "nonexistent.json"
        assert main(["lint", str(missing)]) == 1
        captured = capsys.readouterr()
        assert f"Error: file {missing} not found." in captured.err
        assert captured.out == ""

    def test_directory_path(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["lint", str(tmp_path)]) == 1
        assert "is a directory, expected a JSON file" in capsys.readouterr().err

    def test_invalid_json(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text("not json", encoding="utf-8")
        assert main(["lint", str(bad)]) == 1
        captured = capsys.readouterr()
        assert "Validation FAILED" in captured.err
        assert captured.out == ""

    def test_schema_error(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        bad = tmp_path / "schema.json"
        bad.write_text(json.dumps({"images": []}), encoding="utf-8")
        assert main(["lint", str(bad)]) == 1
        assert "Validation FAILED" in capsys.readouterr().err
