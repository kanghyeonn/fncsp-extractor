import pdfplumber
import pandas as pd

def pdf_tables_to_html(pdf_path, output_path):
    """테이블 구조를 완벽하게 보존하는 HTML 변환"""

    html_parts = ['''
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }
        .page {
            background: white;
            padding: 40px;
            margin-bottom: 30px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .page-number {
            color: #666;
            font-size: 14px;
            margin-bottom: 20px;
        }
        table {
            border-collapse: collapse;
            width: 100%;
            margin: 20px 0;
            background: white;
        }
        th {
            background-color: #4CAF50;
            color: white;
            font-weight: bold;
            padding: 12px;
            text-align: left;
            border: 1px solid #ddd;
        }
        td {
            border: 1px solid #ddd;
            padding: 10px;
            vertical-align: top;
        }
        tr:nth-child(even) {
            background-color: #f9f9f9;
        }
        tr:hover {
            background-color: #f5f5f5;
        }
        .text-content {
            margin: 20px 0;
            line-height: 1.6;
            white-space: pre-wrap;
        }
    </style>
</head>
<body>
''']

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            html_parts.append(f'<div class="page">')
            html_parts.append(f'<div class="page-number">Page {page_num} of {len(pdf.pages)}</div>')

            # 테이블 추출
            tables = page.extract_tables()

            if tables:
                for table_idx, table in enumerate(tables, 1):
                    if not table:
                        continue

                    # pandas DataFrame으로 변환하여 HTML 생성
                    df = pd.DataFrame(table[1:], columns=table[0] if table[0] else None)

                    # 빈 값 처리
                    df = df.fillna('')

                    # HTML 테이블 생성
                    table_html = df.to_html(
                        index=False,
                        classes='data-table',
                        border=0,
                        escape=False
                    )

                    html_parts.append(f'<div class="table-container">')
                    html_parts.append(table_html)
                    html_parts.append('</div>')

            # 테이블이 아닌 텍스트 추출
            text = page.extract_text()
            if text:
                html_parts.append('<div class="text-content">')
                html_parts.append(text.replace('\n', '<br>'))
                html_parts.append('</div>')

            html_parts.append('</div>')

    html_parts.append('</body></html>')

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(html_parts))

    print(f"✓ 변환 완료: {output_path}")
