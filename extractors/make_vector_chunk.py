import uuid
from typing import List, Dict, Any


# ---------------------------
# 1. 유효 chunk 판별
# ---------------------------
def is_valid_chunk(text: str) -> bool:
    if not text:
        return False
    if len(text.strip()) < 30:
        return False
    if any(x in text for x in [
        "정보가 포함되어 있다",
        "선택합니다",
        "입력합니다"
    ]):
        return False
    return True


# ---------------------------
# 2. 섹션별 후처리 (최소)
# ---------------------------
def normalize_by_section(section: str, text: str) -> str:
    if section in ("인력 구성 현황", "보유 지식재산권"):
        # 이름/번호 나열 완화
        text = text.replace("성명은", "")
        text = text.replace("등록/출원번호는", "")
    return text.strip()


# ---------------------------
# 3. 텍스트 길이 분할
# ---------------------------
def split_long_text(text: str, max_len: int = 600) -> List[str]:
    if len(text) <= max_len:
        return [text]

    sentences = text.split(". ")
    chunks, current = [], ""

    for s in sentences:
        if len(current) + len(s) < max_len:
            current += s + ". "
        else:
            chunks.append(current.strip())
            current = s + ". "

    if current:
        chunks.append(current.strip())

    return chunks


# ---------------------------
# 4. 최종 빌더
# ---------------------------
def build_vector_chunks(
    structured_chunks: List[Dict[str, str]],
    company_name: str,
) -> List[Dict[str, Any]]:

    results = []
    seen_texts = set()

    for c in structured_chunks:
        section = c["section"]
        text = c["text"]
        # source = c.get("source", "unknown")

        if not is_valid_chunk(text):
            continue

        text = normalize_by_section(section, text)

        for part in split_long_text(text):
            if part in seen_texts:
                continue
            seen_texts.add(part)

            results.append(
                {
                    "id": f"{company_name}_{uuid.uuid4().hex[:8]}",
                    "text": part,
                    "metadata": {
                        "company": company_name,
                        "section": section,
                        "doc_type": "business_plan",
                        # "source": source,
                    },
                }
            )

    return results
