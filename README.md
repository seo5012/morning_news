# 아침 미장 브리핑

매일 전날의 미국 증시 핵심 뉴스를 수집해 아침 9시에 이메일로 보내는 무료 Workflow 프로젝트입니다.

## 주요 기능
- Yahoo Finance, Google News, CNBC 등 공개 RSS에서 최근 24시간 뉴스 수집
- 중복 제거와 시장 키워드 기반 우선순위 정렬
- 무료 로컬 Ollama AI 요약, 미설치 시 추출형 요약 자동 폴백
- 공식 MCP Python SDK를 이용한 SMTP 이메일 발송
- Windows 작업 스케줄러를 통한 매일 09:00 실행
- 실행 결과를 `output/latest.html`로 저장

## 사용 기술
- Python 3.11 이상
- RSS/XML 수집: `requests`, Python 표준 라이브러리
- AI 요약: Ollama 로컬 모델(무료) 또는 내장 추출형 요약
- Workflow 연동: MCP 공식 SDK
- 이메일: SMTP, Gmail 앱 비밀번호 권장

## 시스템 처리 흐름
```mermaid
flowchart LR
    A[Windows Scheduler 09:00] --> B[news_agent.py]
    B --> C[RSS 뉴스 수집]
    C --> D[중복 제거 및 랭킹]
    D --> E{Ollama 실행 중?}
    E -->|예| F[로컬 AI 요약]
    E -->|아니오| G[추출형 요약]
    F --> H[HTML 브리핑 생성]
    G --> H
    H --> I[MCP Email Server]
    I --> J[SMTP 발송]
```

## 설치

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

SMTP와 수신 주소는 `.env`에 설정합니다. Gmail은 일반 비밀번호가 아닌 앱 비밀번호를 사용하세요.

PowerShell에서 실행할 때는 프로젝트 루트에서 `.env`를 환경변수로 읽을 수 있도록 아래처럼 실행합니다.

```powershell
Get-Content .env | ForEach-Object {
  if ($_ -and $_ -notmatch '^#') {
    $name, $value = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim(), 'Process')
  }
}
python news_agent.py
```

## 무료 로컬 AI 설정(선택)

Ollama가 없으면 AI 없이도 프로젝트가 실행됩니다.

1. <https://ollama.com/download>에서 Ollama 설치
2. 모델 다운로드: `ollama pull llama3.2:3b`
3. `.env`의 `OLLAMA_BASE_URL`과 `OLLAMA_MODEL` 설정

AI가 실행 중이지 않거나 요청에 실패하면 추출형 요약으로 자동 전환합니다.

## Windows 매일 실행

작업 스케줄러에서 새 작업을 만들고 다음을 설정합니다.

- 트리거: 매일 오전 9:00
- 프로그램: 프로젝트의 `.venv\Scripts\python.exe`
- 인수: `C:\경로\News\news_agent.py`
- 시작 위치: 프로젝트 폴더
- `.env` 로딩을 위해 위 환경변수 설정 스크립트를 감싸는 `.bat` 또는 PowerShell 래퍼를 사용

`run_daily.ps1` 예시:

```powershell
Set-Location "C:\경로\News"
Get-Content .env | ForEach-Object {
  if ($_ -and $_ -notmatch '^#') {
    $name, $value = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim(), 'Process')
  }
}
& ".\.venv\Scripts\python.exe" ".\news_agent.py"
```

## 테스트

```powershell
python -m pytest
```
