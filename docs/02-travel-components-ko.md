# 채팅에서 조합하는 A2UI 여행 컴포넌트

로컬 웹앱의 `/travel.html`에서 원하는 도시와 여행 정보를 자연어로 요청합니다. 모델이 도시·섹션·순서를 고르면 Python API가 해당 응답 전용 A2UI 1.0 Surface를 조합합니다. AI SDK의 `data-a2ui` 메시지 안에 `createSurface`, `updateComponents`, `updateDataModel`을 전달하고, 채팅 메시지 안에서 Lit 렌더러가 처리합니다. 날짜 조회와 유류비 계산 버튼은 `/api/actions`에 액션을 보내고 응답 패치를 현재 Surface에 적용합니다.

## 공식 기본 카탈로그에서 지원하는 요소

| 종류 | A2UI 1.0 Basic Catalog |
| --- | --- |
| 레이아웃 | `Row`, `Column`, `List`, `Card`, `Tabs`, `Modal`, `Divider` |
| 표시 및 미디어 | `Text`, `Image`, `Icon`, `Video`, `AudioPlayer` |
| 입력 | `Button`, `TextField`, `CheckBox`, `ChoicePicker`, `Slider`, `DateTimeInput` |

| 응답 섹션 | 실제 사용하는 요소 |
| --- | --- |
| 여행 동선 | `RouteMap`(커스텀), `Tabs`, `List`, `Row`, `Text`, `Button`, `openUrl` |
| 날씨·환율 | `DateTimeInput`, `Button`, `Card`, 데이터 바인딩 |
| 쇼핑 | `List`, `Card`, `Image`, `Text`, `Button`, `openUrl` |
| 지도 | `RouteMap`(커스텀) |
| 유류비 | `Slider`, `TextField`, `Button`, 서버 계산 결과 바인딩 |

기본 카탈로그에는 지도, 경로, 차트, 데이터 테이블 전용 요소가 없습니다. 확대·이동할 수 있는 지도와 지도 위 경로는 도메인 카탈로그 및 해당 렌더러가 담당합니다. Google Maps의 실험적 Agentic UI toolkit은 `GoogleMap`과 `PlaceDetailsCompact`를 제공합니다. 차트와 표를 전용 요소로 제공하려면 앱의 카탈로그와 렌더러에 해당 요소를 등록할 수 있습니다.

[공식 Basic Catalog Guide](https://a2ui.org/specification/v1.0-basic-catalog-implementation-guide/) · [카탈로그 개념과 확장](https://a2ui.org/concepts/catalogs/) · [Google Maps Agentic UI toolkit](https://developers.google.com/maps/ai/agentic-ui-toolkit)

## 실시간 자료

도시 이름만 알면 어디든 조회합니다. 구현은 `src/live.py`에 있고 API 키는 필요 없습니다.

| 자료 | 출처 | 캐시 |
| --- | --- | --- |
| 도시 검색, 16일 예보 | [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) | 1일, 10분 |
| 환율 | [Frankfurter](https://frankfurter.dev/v1/) 기준환율 | 10분 |
| 명소, 쇼핑몰, 사진 | [Wikipedia API](https://www.mediawiki.org/wiki/API:Main_page) (사진은 각 파일의 라이선스) | 1일 |

- 명소는 도시 중심 12km 안의 문서를 많이 링크된 순으로 찾고, 짧은 설명의 분류어로 거릅니다. 방문 순서는 가장 가까운 곳을 차례로 잇습니다. 추천 품질은 Wikipedia의 수록 범위를 따릅니다.
- Wikipedia는 익명 호출 한도가 낮습니다. 한도에 걸리면 잠시 기다려야 하며, `.env`의 `TRAVEL_USER_AGENT`에 연락처를 포함한 식별자를 넣으면 한도가 늘어납니다.
- 유류 단가는 실시간 출처가 없어 사용자가 입력합니다.

## 입력 폼 시퀀스

다음 답변에 필요한 입력은 A2UI 폼으로 받습니다. 구현은 `src/travel_form.py`에 있습니다.

1. 여행 조건 폼: 도시(자유 입력), 기간, 시작 날짜, 보고 싶은 정보 (`submit_trip`)
2. 결과와 방문지 확정 폼: 방문할 곳, 메모 (`submit_itinerary`)
3. 확정 일정: 새 조건으로 다시 시작 (`submit_restart`)

폼은 `ChoicePicker`, `Slider`, `DateTimeInput`, `TextField`, `Button`으로 구성합니다. 이름이 `submit_`으로 시작하는 액션은 다음 채팅 턴이 되고, 서버는 모델 호출 없이 값을 검증해 다음 화면을 만듭니다. 도시를 정하지 않은 자연어 요청에도 1번 폼이 나옵니다.

## 동선 지도

A2UI 기본 카탈로그에는 지도 요소가 없어 `web/src/travel-catalog.js`에서 `RouteMap`을 추가한 카탈로그를 정의합니다. Leaflet과 OpenStreetMap 타일을 사용하며, 브라우저가 `tile.openstreetmap.org`에 접속합니다. 점선은 방문 순서를 잇는 직선입니다.
