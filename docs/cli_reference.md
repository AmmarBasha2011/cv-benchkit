# CLI Reference

`cv-benchkit` provides commands to convert, validate, summarize, audit and filter computer-vision datasets.

```bash
cv-benchkit [-h] [--version] {convert,validate,stats,lint,filter} ...
```

| Subcommand | Description |
|------------|-------------|
| `convert` | Convert between dataset formats. |
| `validate` | Validate a COCO JSON file. |
| `stats` | Print summary statistics of a COCO JSON file. |
| `lint` | Audit a COCO JSON file for dataset quality issues. |
| `filter` | Filter a COCO dataset by category or bounding-box area. |

| Option | Description |
|--------|-------------|
| `-h`, `--help` | Display help and exit. |
| `--version` | Display the program version and exit. |

A subcommand is required to perform an operation. Use `cv-benchkit --help` or `cv-benchkit <subcommand> --help` for help. Use `cv-benchkit --version` to display the version without running a subcommand.

---

## `cv-benchkit convert`

Convert annotations between COCO, YOLO and Pascal VOC formats.

```bash
cv-benchkit convert --from {coco,yolo,voc} --to {coco,yolo,voc} \
    --input INPUT_PATH --output OUTPUT_PATH \
    [--image-width IMAGE_WIDTH] [--image-height IMAGE_HEIGHT] \
    [--categories CATEGORIES [CATEGORIES ...]]
```

### Options

| Flag | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `--from` | `coco` \| `yolo` \| `voc` | Yes | — | Source format. |
| `--to` | `coco` \| `yolo` \| `voc` | Yes | — | Target format. |
| `--input` | path | Yes | — | Input file or directory. |
| `--output` | path | Yes | — | Output directory. |
| `--image-width` | int | YOLO source only | `None` | Image width (required for YOLO source). |
| `--image-height` | int | YOLO source only | `None` | Image height (required for YOLO source). |
| `--categories` | one or more strings | YOLO/VOC source only | `None` | Category names (required for YOLO/VOC source). |
| `-h`, `--help` | — | No | — | Show help and exit. |

### Behaviour

- `--from` and `--to` must differ; otherwise the command exits with code `1`.
- **COCO source**: `--input` is a COCO JSON file. It is validated, then written as YOLO `.txt` or VOC `.xml` files into `--output`.
- **YOLO source**: `--input` is a directory of YOLO `.txt` label files. `--categories`, `--image-width` and `--image-height` are required; the given width/height is applied to every image.
- **VOC source**: `--input` is a directory of VOC XML files. `--categories` is required.
- When the target is `coco`, the output is written to `<output>/annotations.json`.
- **Input checks**: before converting, the command checks its inputs. If a check fails, it prints an error to stderr and exits with code `1`:
  - `--input` must exist.
  - With `--from coco`, `--input` must be a JSON file, not a directory.
  - With `--from yolo` or `--from voc`, `--input` must be a directory, not a file.
  - With `--from yolo`, `--image-width` and `--image-height` must both be given and must be positive integers (greater than `0`).

### Examples

```bash
# COCO -> YOLO
cv-benchkit convert --from coco --to yolo --input annotations.json --output labels/

# YOLO -> COCO
cv-benchkit convert --from yolo --to coco --input labels/ --output out/ \
    --image-width 640 --image-height 480 --categories cat dog

# VOC -> COCO
cv-benchkit convert --from voc --to coco --input voc_xml/ --output out/ \
    --categories cat dog
```

---

## `cv-benchkit validate`

Validate a COCO JSON file.

```bash
cv-benchkit validate FILE
```

### Arguments

| Argument | Description |
|----------|-------------|
| `FILE` | Path to the COCO JSON file. |
| `-h`, `--help` | Show help and exit. |

On success, prints a summary such as:

```
Valid COCO dataset: 10 images, 42 annotations, 3 categories.
```

If the file does not exist or fails validation, an error is printed to stderr and the command exits with code `1`.

---

## `cv-benchkit stats`

Print summary statistics of a COCO JSON file.

```bash
cv-benchkit stats [--json] FILE
```

### Arguments and options

| Argument / flag | Description |
|-----------------|-------------|
| `FILE` | Path to the COCO JSON file. |
| `--json` | Print the statistics as JSON. |
| `-h`, `--help` | Show help and exit. |

### Output

By default the command prints a text report with these sections:

- **Dataset overview**: number of images, annotations and categories, the mean and median annotations per image, and the number of images with no annotations.
- **Box scales (COCO area)**: how many annotations are small (area below 32^2), medium (32^2 up to 96^2) or large (96^2 and above), with counts and percentages.
- **Category distribution**: the count and percentage of annotations for each category, most frequent first.
- **Aspect ratio (w / h)**: the minimum, median, maximum and mean width-to-height ratio of the bounding boxes. Boxes with zero height are skipped. If no box qualifies, the values show `n/a`.

With `--json`, the same statistics are printed as JSON under the keys `overview`, `box_scales`, `categories` and `aspect_ratio`.

### Errors

If the file does not exist, is a directory, or fails COCO validation, an error is printed to stderr and the command exits with code `1`. Otherwise it exits with code `0`.

---

## `cv-benchkit lint`

Audit a valid COCO JSON file for dataset quality issues.

```bash
cv-benchkit lint [--strict] [--json] FILE
```

### Arguments and options

| Argument / flag | Description |
|-----------------|-------------|
| `FILE` | Path to the COCO JSON file. |
| `--strict` | Exit with code `1` if the audit finds any issues. |
| `--json` | Print the lint report as JSON. |
| `-h`, `--help` | Show help and exit. |

### Audit rules

| Rule | Reports |
|------|---------|
| `out_of_bounds` | Boxes with `x < 0`, `y < 0`, `x + width > image width`, or `y + height > image height`. |
| `duplicate_annotations` | Groups of annotations with the same image ID, category ID, and bounding box. |
| `unused_categories` | Categories with no annotations. |
| `unannotated_images` | Images with no annotations. |
| `degenerate_boxes` | Boxes with zero or negative width or height. |

### Output and examples

The default text report prints `No issues found.` for a clean file. When the audit finds issues, it groups them by rule and ends with `Found N issue(s).` For example, `cv-benchkit lint annotations.json` might print:

```text
Unused categories (1)
  category 2 (cat) has no annotations

Found 1 issue(s).
```

Use `cv-benchkit lint --strict --json annotations.json` to produce a machine-readable report and fail a CI check if the audit finds issues. For the same input, the JSON report is:

```json
{
  "summary": {
    "total_issues": 1,
    "out_of_bounds": 0,
    "duplicate_annotations": 0,
    "unused_categories": 1,
    "unannotated_images": 0,
    "degenerate_boxes": 0
  },
  "issues": {
    "out_of_bounds": [],
    "duplicate_annotations": [],
    "unused_categories": [{"id": 2, "name": "cat"}],
    "unannotated_images": [],
    "degenerate_boxes": []
  }
}
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | The audit completed. With `--strict`, this also means it found no issues. |
| `1` | `--strict` found issues, or `FILE` is missing, is a directory, contains invalid JSON, or fails COCO validation. |
| `2` | Argument parsing error, such as omitting `FILE`. |

---

## `cv-benchkit filter`

Filter a COCO dataset by category or bounding-box area. The result is written to the COCO JSON file given with `-o`. Use an output path that differs from `FILE` to keep the original: the command does not check for this, so using the same path would overwrite the input.

```bash
cv-benchkit filter -o OUTPUT [--categories CATEGORIES] \
    [--min-area MIN_AREA] [--max-area MAX_AREA] \
    [--drop-empty-images] FILE
```

### Arguments and options

| Argument / flag | Required | Description |
|-----------------|----------|-------------|
| `FILE` | Yes | Path to the input COCO JSON file. |
| `-o`, `--output OUTPUT` | Yes | Path to the output COCO JSON file. |
| `--categories CATEGORIES` | No | Comma-separated category names or IDs. |
| `--min-area MIN_AREA` | No | Drop annotations with area smaller than this value. |
| `--max-area MAX_AREA` | No | Drop annotations with area larger than this value. |
| `--drop-empty-images` | No | Remove images that have no remaining annotations. |
| `-h`, `--help` | No | Show help and exit. |

### Behaviour

- `--categories` takes one comma-separated value, for example `cat,dog` or `1,3`. This differs from `convert`, where category names are separated by spaces. Each entry is matched as a category name first, then as an integer category ID. Spaces around entries are ignored.
- `--min-area` and `--max-area` compare against each annotation's `area` field. An annotation whose area equals the limit is kept.
- When several filters are given, an annotation must pass all of them to be kept.
- Images are kept by default, even if all their annotations were removed. Use `--drop-empty-images` to remove them.
- The category list in the output file is not changed.
- On success, the command prints the output path, the number of annotations kept and dropped, the number of images remaining and the number of empty images removed, and exits with code `0`.

### Example

```bash
# Keep only "person" and "car" boxes with an area of at least 1024
cv-benchkit filter annotations.json -o filtered.json \
    --categories person,car --min-area 1024 --drop-empty-images
```

### Errors

The command prints an error to stderr and exits with code `1` if:

- the input file does not exist or is a directory;
- `--min-area` is greater than `--max-area`;
- the input is not a valid COCO file;
- `--categories` contains no names or IDs, or names a category that is not in the file;
- the output file cannot be written, for example because its folder does not exist.

---

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success. |
| `1` | Command error (for example, a missing file or validation failure), or findings from `lint --strict`. |
| `2` | Argument parsing error (raised by `argparse`, e.g. missing required flag). |
