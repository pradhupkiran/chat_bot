"""Split text into overlapping chunks, keeping table-like lines whole."""


def chunk_text(text: str, target_chars: int = 900, overlap: int = 150) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    # split on blank lines / line breaks into paragraphs first
    paras = [p.strip() for p in text.replace("\r", "").split("\n") if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paras:
        if len(buf) + len(para) + 1 <= target_chars:
            buf = f"{buf}\n{para}" if buf else para
        else:
            if buf:
                chunks.append(buf)
            # start new buffer, carry a little overlap from the tail of the last chunk
            tail = buf[-overlap:] if buf else ""
            buf = (tail + "\n" + para).strip() if tail else para
            # a single very long paragraph: hard-split it
            while len(buf) > target_chars:
                chunks.append(buf[:target_chars])
                buf = buf[target_chars - overlap:]
    if buf:
        chunks.append(buf)
    return chunks
