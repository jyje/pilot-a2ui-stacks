<div align="center">

# jyje/pilot-a2ui-stacks

🧪 에이전트가 생성하는 인터페이스를 재현 가능하게 살펴보는 파일럿

[English](README.md) / [한국어](README-ko.md)

</div>

## 개요

Python 로컬 API가 A2UI 1.0 예제 메시지를 반환하고, 공식 `@a2ui/web_core`와 `@a2ui/lit` 렌더러가 화면에 표시합니다. 모델 키 없이 예제를 바꾸며 화면 생성, 구성요소 구조, 데이터 바인딩을 확인합니다. 실제 에이전트와 액션 왕복 통신은 아직 포함하지 않습니다.

## 실행

첫 번째 터미널에서 `cd src && uv sync && uv run python server.py`를 실행합니다. 두 번째 터미널에서 `cd web && npm ci && npm run dev`를 실행하고 표시된 주소를 엽니다.

## 검증

`cd src && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest`와 `cd web && npx playwright install chromium && npm test && npm run build`를 실행합니다.

## 참고

- [A2UI 클라이언트 통합](https://a2ui.org/guides/client-integration/)
- [A2UI 메시지](https://a2ui.org/concepts/messages/)
- [공식 Lit 렌더러](https://github.com/a2ui-project/a2ui/tree/main/typescript/renderers/lit)
