from typing import Dict, List, Any


def clean_text(text: str) -> str:
    """줄바꿈 및 공백 정리"""
    if not text:
        return ""
    return " ".join(text.replace("\\n", " ").split())


def particle_eun_neun(word: str) -> str:
    """받침 여부에 따라 은/는 선택"""
    if not word:
        return "는"
    last = ord(word[-1]) - 0xAC00
    return "은" if last % 28 != 0 else "는"


def dict_to_sentence(d: Dict[str, Any]) -> str:
    """key-value dict를 문장으로 변환 (은/는 자동 처리)"""
    sentences = []
    for k, v in d.items():
        particle = particle_eun_neun(k)
        if isinstance(v, str):
            sentences.append(f"{k}{particle} {clean_text(v)}이다.")
        else:
            sentences.append(f"{k} 관련 정보가 포함되어 있다.")
    return " ".join(sentences)


def list_of_dicts_to_sentence(
    title: str, items: List[Dict[str, Any]]
) -> str:
    """dict list를 하나의 섹션 문장으로 변환 (key은/는 형태)"""
    result = []

    for item in items:
        parts = []
        for k, v in item.items():

            if k is None or k == "None":
                continue

            particle = particle_eun_neun(k)
            if isinstance(v, str):
                parts.append(f"{k}{particle} {clean_text(v)}")
            else:
                parts.append(f"{k} 관련 정보가 포함되어 있다")
        result.append(", ".join(parts) + ".")

    return " ".join(result)


def business_model_to_sentence(bm: Dict[str, str]) -> str:
    """비즈니스 모델 전용 문장화"""
    return (
        "비즈니스 모델은 다음과 같다. "
        f"핵심 파트너는 {clean_text(bm.get('핵심 파트너', ''))}이며, "
        f"핵심 활동은 {clean_text(bm.get('핵심 활동', ''))}이다. "
        f"핵심 자원으로는 {clean_text(bm.get('핵심 자원', ''))}을 보유하고 있다. "
        f"가치 제안은 {clean_text(bm.get('가치 제안', ''))}이며, "
        f"고객 세그먼트는 {clean_text(bm.get('고객 세그먼트', ''))}이다. "
        f"수익 구조는 {clean_text(bm.get('수익 구조', ''))}로 구성된다."
    )


def market_to_sentence(title: str, market: Dict[str, str]) -> str:
    """TAM / SAM / SOM 문장화"""
    return (
        f"{title}은 다음과 같이 정의된다. "
        f"시장 정의는 {clean_text(market.get('시장 정의', ''))}이며, "
        f"시장 규모는 {clean_text(market.get('시장 규모', ''))}이다."
    )


def convert_business_plan_to_chunks(data: Dict[str, Any]) -> List[Dict[str, str]]:
    """전체 사업계획서 JSON → 섹션별 문장 chunk 변환"""
    chunks = []

    for section, value in data.items():
        # 1) 리스트 형태 섹션
        if isinstance(value, list):
            text = list_of_dicts_to_sentence(section, value)

        # 2) 비즈니스 모델
        elif section == "창업 아이템 비즈니스 모델":
            text = business_model_to_sentence(value)

        # 3) 시장 (TAM / SAM / SOM)
        elif section in ("TAM", "SAM", "SOM"):
            text = market_to_sentence(section, value)

        # 4) 단일 dict 섹션
        elif isinstance(value, dict):
            text = dict_to_sentence(value)

        else:
            continue

        chunks.append(
            {
                "section": section,
                "text": text,
            }
        )

    return chunks
