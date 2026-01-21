# 사업계획서 텍스트 추출 파이프라인

한글(HWP) 및 PDF 형식의 사업계획서를 자동으로 처리하여 벡터 데이터베이스에 저장하는 End-to-End 파이프라인입니다.

## 주요 기능

- **HWP → PDF 변환**: 한글 문서를 PDF로 자동 변환
- **PDF → HTML 변환**: 테이블 구조를 보존하면서 HTML로 변환
- **구조화된 데이터 추출**: 사업계획서의 주요 섹션별 데이터 추출
- **자연어 문장 생성**: 추출된 데이터를 자연스러운 한국어 문장으로 변환
- **벡터 DB 저장**: 임베딩 생성 후 PostgreSQL 벡터 DB에 저장

## 프로젝트 구조

```
.
├── end2end.py                    # 전체 파이프라인 실행
├── hwp2pdf.py                    # HWP → PDF 변환
├── pdf2thml.py                   # PDF → HTML 변환
├── html2raw_text.py              # HTML → 구조화 텍스트 추출
├── raw_text2structure_text.py    # 구조화 텍스트 → 자연어 문장 변환
└── make_vector_chunk.py          # 벡터 DB용 청크 생성
```

## 설치 및 요구사항

### 필수 패키지

```bash
pip install pdfplumber pandas beautifulsoup4 pywin32
```

### 시스템 요구사항

- **Windows OS**: HWP 변환을 위해 한글 프로그램 설치 필요
- **Python 3.8+**
- **PostgreSQL**: 벡터 DB 저장용

## 사용 방법

### 기본 실행

```python
from end2end import run_pipeline

chunks = run_pipeline(
    business_plan_dir=r"C:\path\to\사업계획서",
    work_dir=r"C:\path\to\workspace"
)
```

### 파라미터 설명

- `business_plan_dir`: 사업계획서 파일들이 있는 디렉토리 (HWP/PDF)
- `work_dir`: 작업 결과물이 저장될 디렉토리

### 출력 구조

```
work_dir/
├── pdf/           # 변환된 PDF 파일
├── html/          # 변환된 HTML 파일
└── output/        # 최종 JSON 결과 파일
```

## 처리 파이프라인

### 1단계: 파일 탐색
- 지정된 디렉토리에서 "사업계획서"가 포함된 HWP/PDF 파일 검색
- Unicode 정규화를 통한 안정적인 파일명 매칭

### 2단계: PDF 변환
- HWP 파일의 경우 win32com을 사용하여 PDF로 변환
- 이미 PDF인 경우 그대로 사용

### 3단계: HTML 변환
- pdfplumber를 사용하여 테이블 구조 보존
- 페이지별 텍스트 및 테이블 추출

### 4단계: 데이터 추출
추출되는 주요 섹션:
- 회사 개요 (회사 이름, 연혁)
- CEO 정보 (이름, 학력, 경력)
- 창업 아이템 소개
- 비즈니스 모델 (핵심 파트너, 활동, 자원, 가치 제안 등)
- 시장 분석 (TAM, SAM, SOM)
- SWOT 분석
- 마케팅 및 광고 전략
- 인력 구성 현황
- 보유 지식재산권

### 5단계: 자연어 변환
- 추출된 key-value 데이터를 자연스러운 한국어 문장으로 변환
- 조사(은/는) 자동 처리
- 섹션별 맞춤 문장 템플릿 적용

### 6단계: 벡터 청크 생성
- 중복 제거 및 유효성 검증
- 600자 기준 텍스트 분할
- 메타데이터 추가 (회사명, 섹션명, 문서 타입)

### 7단계: DB 저장
- 임베딩 모델을 통한 벡터 생성
- PostgreSQL 벡터 DB에 저장

## 커스터마이징

### 추출 섹션 변경

`html2raw_text.py`의 매핑 수정:

```python
mapping1 = {
    "회사 개요": "회사 이름",
    "새로운 섹션": "헤더명",
    # 추가 매핑...
}
```

### 테이블 병합 설정

비즈니스 모델 등 페이지에 걸쳐 분리된 테이블 병합:

```python
headers_to_merge = [
    "핵심 파트너", 
    "핵심 활동",
    # 추가 헤더...
]
```

### 본문 텍스트 추출 구간 설정

```python
start_keywords = ["창업아이템 개발동기", "핵심 키워드"]
end_keywords = ["2-3.", "3. 성장 전략"]
```

### 청크 검증 규칙 수정

`make_vector_chunk.py`의 `is_valid_chunk()` 함수 수정:

```python
def is_valid_chunk(text: str) -> bool:
    if len(text.strip()) < 30:  # 최소 길이
        return False
    if any(x in text for x in ["제외할_문구"]):
        return False
    return True
```

## 로깅

파이프라인 실행 시 상세한 로그가 출력됩니다:

```
2024-01-21 10:00:00 - INFO - 파이프라인 시작
2024-01-21 10:00:01 - INFO - 5개의 사업계획서 파일을 찾았습니다.
2024-01-21 10:00:02 - INFO - [1/5] 처리 시작: 회사A_사업계획서.hwp
2024-01-21 10:00:03 - INFO - HWP → PDF 변환 시작
...
2024-01-21 10:05:00 - INFO - 파이프라인 완료
2024-01-21 10:05:00 - INFO - 성공: 5개 | 실패: 0개
```

## 에러 처리

- 파일별 독립적인 에러 처리로 일부 실패 시에도 전체 파이프라인 계속 실행
- 섹션별 추출 실패 시 해당 섹션만 스킵
- 상세한 에러 로그로 문제 추적 용이

## 주의사항

1. **HWP 변환**: Windows 환경에서만 동작하며, 한글 프로그램이 설치되어 있어야 합니다.
2. **파일명**: 반드시 "사업계획서"라는 단어가 포함되어야 처리됩니다.
3. **메모리**: 대용량 파일 처리 시 충분한 메모리가 필요합니다.
4. **DB 커밋**: 100개 파일마다 자동 커밋됩니다.

## 성능 최적화

- PDF/HTML 변환 결과 캐싱 (재실행 시 스킵)
- 배치 처리로 DB 커밋 횟수 최소화
- 중복 텍스트 자동 제거
