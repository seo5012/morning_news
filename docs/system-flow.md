# 시스템 처리 흐름도

```mermaid
flowchart TD
    T[매일 오전 09:00<br/>Windows 작업 스케줄러] --> A[뉴스 에이전트 실행]
    A --> B[RSS 피드 읽기]
    B --> C[최근 24시간 필터]
    C --> D[중복 제거]
    D --> E[미장 키워드 랭킹]
    E --> F{Ollama 서버 확인}
    F -->|사용 가능| G[로컬 Llama 요약]
    F -->|없거나 실패| H[추출형 요약 폴백]
    G --> I[HTML 브리핑 생성]
    H --> I
    I --> J[로컬 MCP 이메일 서버 호출]
    J --> K[SMTP 시작 TLS 전송]
    K --> L[수신자 이메일]
    I --> M[output/latest.html 저장]
```
