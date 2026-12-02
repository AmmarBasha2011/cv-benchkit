"""Tests for CVAT XML 1.1 to COCO conversion."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cv_benchkit import cvat_to_coco

SAMPLE_XML = """\
<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="img_001.jpg" width="640" height="480">
    <box label="person" xtl="100.0" ytl="50.0" xbr="200.0" ybr="300.0" occluded="0" />
    <box label="bicycle" xtl="20.0" ytl="30.0" xbr="70.0" ybr="90.0" occluded="1" />
  </image>
</annotations>
"""


def test_cvat_to_coco_from_xml_string() -> None:
    result = cvat_to_coco(SAMPLE_XML)

    assert result["images"] == [{"id": 0, "file_name": "img_001.jpg", "width": 640, "height": 480}]
    assert result["categories"] == [
        {"id": 1, "name": "bicycle", "supercategory": ""},
        {"id": 2, "name": "person", "supercategory": ""},
    ]
    assert result["annotations"] == [
        {
            "id": 1,
            "image_id": 0,
            "category_id": 2,
            "bbox": [100.0, 50.0, 100.0, 250.0],
            "area": 25000.0,
            "iscrowd": 0,
        },
        {
            "id": 2,
            "image_id": 0,
            "category_id": 1,
            "bbox": [20.0, 30.0, 50.0, 60.0],
            "area": 3000.0,
            "iscrowd": 0,
        },
    ]


def test_cvat_to_coco_from_file(tmp_path: Path) -> None:
    xml_path = tmp_path / "annotations.xml"
    xml_path.write_text(SAMPLE_XML, encoding="utf-8")

    assert cvat_to_coco(xml_path) == cvat_to_coco(str(xml_path))


def test_cvat_to_coco_uses_explicit_category_order() -> None:
    result = cvat_to_coco(SAMPLE_XML, category_names=["person", "bicycle"])

    assert [category["name"] for category in result["categories"]] == ["person", "bicycle"]
    assert [annotation["category_id"] for annotation in result["annotations"]] == [1, 2]


def test_cvat_to_coco_keeps_images_without_boxes() -> None:
    xml = """\
<annotations>
  <image id="7" name="empty.jpg" width="320" height="240" />
</annotations>
"""

    result = cvat_to_coco(xml)

    assert result["images"] == [{"id": 7, "file_name": "empty.jpg", "width": 320, "height": 240}]
    assert result["annotations"] == []
    assert result["categories"] == []


def test_cvat_to_coco_rejects_invalid_xml() -> None:
    with pytest.raises(ET.ParseError):
        cvat_to_coco("<annotations><image></annotations>")


def test_cvat_to_coco_rejects_unknown_explicit_category() -> None:
    with pytest.raises(ValueError, match="Unknown CVAT label 'bicycle'"):
        cvat_to_coco(SAMPLE_XML, category_names=["person"])
