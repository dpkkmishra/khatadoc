# Indic Invoice Parser

**Turn Indian invoices and delivery challans into editable JSON and CSV.** The app reads a page with a small vision-language model, maps labels across scripts and puts the extracted fields next to the original for review.

[**Open the interactive demo on Hugging Face ↗**](https://huggingface.co/spaces/dpkkmishra/indic-invoice-parser) · [Run locally](#run-locally) · [Results](#results)

[![Review an English invoice and its extracted items](https://huggingface.co/spaces/dpkkmishra/indic-invoice-parser/resolve/main/assets/preview.png)](https://huggingface.co/spaces/dpkkmishra/indic-invoice-parser)

Start with **English invoice**, **Hindi invoice** or **Mixed challan** to compare the base and fine-tuned predictions. Use **English + Hindi** to explore mixed-script fields. In **Handwritten English**, check the two handwritten line items against the ₹250 total, edit a field and export the result.

The demo uses five fictional documents and saved predictions. The handwriting sample is AI-generated and was read by Qwen3-VL 2B on Apple silicon. Edits stay in your browser. Run locally to process your own files.

## How it works

1. **Prepare the page.** Decode photos and scans, estimate rotation and render PDF pages individually. Text-based DOCX files use their embedded text.
2. **Extract.** A single vision-language model generates fields and row arrays. Choose a full document, a summary without items or a field preset.
3. **Normalize.** Map labels such as `Invoice / Number` to `invoice_number`, keep leading zeros and preserve original scripts. Leave the preset empty to discover fields. Page numbers are filtered out.
4. **Review.** Check GSTINs, amounts and row arithmetic. Select a region on a photo to read a difficult value again. Edit the draft before exporting.

For example, enter `invoice_number, invoice_date, vendor_name, total` in **Automatic fields**. The saved **English + Hindi** example returns

```json
{
  "invoice_number": "TX/84681",
  "invoice_date": "13/06/2027",
  "vendor_name": "दीपा",
  "total": 3533.0
}
```

Add `items` for the line-item table. To match custom labels, use `order_id = PO No | Order Ref`. Requested fields that cannot be found stay `null`.

## Run locally

Use [uv](https://docs.astral.sh/uv/) and Python 3.12. Run commands from the repository root.

```sh
git clone https://github.com/dpkkmishra/indic-invoice-parser.git
cd indic-invoice-parser
uv sync --locked
uv run --no-sync uvicorn indic_invoice_parser.api:app --host 127.0.0.1 --port 8000
```

Open [the workspace](http://127.0.0.1:8000) or [the API explorer](http://127.0.0.1:8000/docs). The default installation supports the saved examples, presets, checks and exports without a GPU or model download.

### Live extraction

Stop the server, install one runtime and restart with the same server command. The first live request downloads the public base model. The trained adapters remain private, so live predictions can differ from the saved examples.

| Platform | Install | Default reader |
| --- | --- | --- |
| Apple silicon | `uv sync --locked --extra mac` | [Qwen3-VL 2B 4-bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit) via MLX |
| NVIDIA GPU | `uv sync --locked --extra gpu` | [Qwen3-VL 2B Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) via Transformers |

Choose **Upload document** or send a request. The API returns an array with one result per page.

```sh
curl -F 'file=@examples/invoice-hi-en.jpg' \
  -F 'fields=invoice_number,invoice_date,vendor_name,items,total' \
  http://127.0.0.1:8000/api/extract
```

The local app accepts PNG, JPEG, WebP, single-frame TIFF, PDF up to eight pages and text-based DOCX. The file limit is 15 MiB. Keep the server on loopback. It is intended for individual review and has no authentication layer.

## Results

A QLoRA adapter trained on 1,613 synthetic GST invoices improved normalized field F1 on a separate 52-page synthetic evaluation. A match requires the right field and value, including the row position. Normalization allows equivalent dates, numbers and label punctuation.

| Model | Normalized field F1 | Strict field F1 | Parsed pages |
| --- | ---: | ---: | ---: |
| Qwen3-VL 2B | 42.44% | 26.18% | 45/52 |
| Qwen3-VL 2B + GST adapter | **69.24%** | **68.67%** | **46/52** |

The **English + Hindi** example uses a separate fine-tuned [Qwen3.5 2B](https://huggingface.co/Qwen/Qwen3.5-2B) model. Across 38 synthetic two-item invoices covering 26 language profiles, it read **38/38 totals**, **19/38 complete tables** and **9/38 entire pages** correctly. These small, templated sets do not establish accuracy on new suppliers.

**Review is essential.** Only two of four real handwritten totals matched. One ₹422.00 total was read as ₹42,200 even on a second pass. Check decimal places, item quantities, names and IDs against the source. Dense tables can also take over a minute.
