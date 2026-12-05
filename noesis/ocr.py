"""Recognize text on bounded page images using bundled CPU models."""
from contextlib import closing


def recover_pages(raw, page_numbers):
    import pypdfium2 as pdfium
    from rapidocr_onnxruntime import RapidOCR

    recognize = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    with closing(pdfium.PdfDocument(raw)) as document:
        for number in page_numbers:
            with closing(document[number - 1]) as page:
                width, height = page.get_size()
                if min(width, height) <= 0:
                    continue
                scale = min(2.5, 2200 / max(width, height))
                with closing(page.render(scale=scale)) as bitmap:
                    image = bitmap.to_pil().convert("RGB")
                    import numpy as np
                    words, _ = recognize(np.asarray(image)[:, :, ::-1].copy())
            text = "\n".join(line[1] for line in (words or []) if float(line[2]) >= 0.55)
            if text.strip():
                yield number, text
