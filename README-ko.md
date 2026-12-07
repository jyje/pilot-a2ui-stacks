<div align="center">

# jyje/pilot-a2ui-stacks

🧪 에이전트가 생성하는 인터페이스를 재현 가능하게 살펴보는 파일럿

[English](README.md) / [한국어](README-ko.md)

</div>

## 개요

Python 로컬 API가 A2UI 1.0 예제 메시지를 반환하고, 공식 `@a2ui/web_core`와 `@a2ui/lit` 렌더러가 화면에 표시합니다. 모델 키 없이 예제를 바꾸며 화면 생성, 구성요소 구조, 데이터 바인딩을 확인합니다. 실제 에이전트와 액션 왕복 통신은 아직 포함하지 않습니다.

## 실행

첫 번째 터미널에서 `cd src && uv sync && uv run python server.py`를 실행합니다. 두 번째 터미널에서 `cd web && pnpm install --frozen-lockfile && pnpm dev`를 실행하고 표시된 주소를 엽니다.

**Generate with an LLM**을 누르면 모델이 기존 A2UI 화면의 텍스트를 생성합니다. `.env.sample`을 `.env`로 복사하고 `LLM_PROVIDER=openai` 또는 `nim`을 지정하세요. ChatGPT는 `src/`에서 `uv run python -m pilot_kit.chatgpt_login`으로 로그인합니다. LangChain의 실험적 비공식 OAuth 연동입니다. 호스팅 NIM에는 로컬 `NVIDIA_API_KEY`를 설정하세요. `LLM_MODEL`로 기본 모델을 바꿀 수 있습니다.

미리보기 안에서 **Generate again**을 누르면 A2UI 액션이 서버로 전송되고 같은 화면의 텍스트가 갱신됩니다.

**Travel data**에서는 AI SDK 채팅으로 국가와 기준일을 선택해 최대 7일치 날씨와 환율을 조회할 수 있습니다. 자연어 조회는 설정된 모델로 요청을 해석합니다. 날씨와 환율은 합성 데이터입니다.

**여행 채팅**에 자연어로 요청하면 모델이 도시와 필요한 섹션을 고르고, A2UI 화면을 답변 안에 조합합니다. [공식 컴포넌트 및 자료 출처](docs/02-travel-components-ko.md)

## 검증

`cd src && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest`와 `cd web && pnpm exec playwright install chromium && pnpm test && pnpm build`를 실행합니다.

## 참고

- [A2UI 클라이언트 통합](https://a2ui.org/guides/client-integration/)
- [A2UI 메시지](https://a2ui.org/concepts/messages/)
- [공식 Lit 렌더러](https://github.com/a2ui-project/a2ui/tree/main/typescript/renderers/lit)
