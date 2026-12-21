# Dessert Ad Studio

**상품 사진 한 장과 짧은 요청으로 광고 문구 3안 · 광고 이미지 · 한글 배너 PNG를 만들어 주는 생성형 AI 서비스입니다.**

Small-business ad banner studio for cafe, bakery, and local-store owners.

The app turns a product photo and a short marketing request into Korean ad copy,
a generated or composed visual, and a downloadable banner with deterministic
Korean text overlay.

### JPEG 재압축과 실제 흠집을 구분하는 실험

[개발용과 평가용 상품을 분리한 검사](docs/product-integrity/case.md)에서 정상 검토 요청은 8/12에서 1/12로, 결함 누락은 4/12에서 0/12로 줄었습니다. 남은 케이크 오탐과 긁힘의 픽셀 차이를 직접 재현할 수 있습니다. 정렬된 합성 이미지에 한정한 결과입니다.

`uv run --python 3.12 evals/product_integrity/check.py`

[저대비 흠집 검증](docs/product-integrity/low-contrast.md)에서는 새 합성 상품 네 종류의 손상 72건 중 14건이 압축 후 정상본과 파일 전체가 같았다. 압축 직전 수정본을 추가한 조건과 결과물만 비교한 조건을 분리했다.

### 가격 수정 후 상품 영역까지 바뀌었는지 확인하기

[독립 검사 코드](evals/price_region_audit.py) · `python evals/price_region_audit.py` (Python 3.10+, 표준 라이브러리)

가격 영역 밖은 원본 RGB와, 안쪽은 배경을 포함한 승인본과 대조합니다. 숫자 8을 1로 바꾸는 7×7 합성 예제에서 정상본은 통과했고, 이전 획 한 픽셀이 남은 경우는 보류했습니다. 정상본의 49개 위치를 한 곳씩 바꾼 입력 49건도 모두 보류했습니다.

적용 범위는 위치가 고정된 무손실 출력입니다. 승인본이 잘못되면 가격 의미 오류를 잡을 수 없고, JPEG 재압축도 차이로 검출합니다. AI 도구로 작성·실행한 독립 검사 예제이며 앱 전체나 실제 사진에 대한 성능 측정은 포함하지 않습니다.

| 5초 요약 | 내용 |
|---|---|
| **무엇을 만드나** | Streamlit 스튜디오에서 상품 사진 + 요청 → 광고 문구 후보 → 이미지 생성 → 결정형(deterministic) 한글 오버레이 → 배너 PNG 다운로드 |
| **엔지니어링 초점** | LangGraph 승인·중단 컨트롤 플레인, 로컬 도구 스위트(MCP), pgvector 검색, trace·run metrics(민감정보 제거), eval 게이트를 CI 단계로 연결 |
| **이번에 다시 돌린 결과** | `pytest -q` → **293 passed, 1 skipped** · `ruff check`/`format --check` 통과 · API `/generate` 스모크 통과 (2026-12-17, Python 3.12 로컬) |
| **주장하지 않는 것** | 유료 프로바이더 이미지 편집 품질(최신 canary는 지연 초과로 실패), 프로덕션 인증·감사 보존, 실사용 트래픽 품질 |
| **먼저 볼 문서** | [증거 색인](docs/evidence/README.md) · [아키텍처](#architecture) · [ADR 18건](docs/adr) · [최종 목표](docs/reference/dessert-ad-studio-final-outcome.md) |

## 빠른 실행 (키 없이)

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
uvicorn api.main:app --reload --port 8000      # API
streamlit run app/streamlit_app.py             # 스튜디오 (http://localhost:8501)
pytest -q                                      # 회귀 테스트
```

기본 백엔드는 mock이라 API 키 없이 끝까지 돌아갑니다. 선택 사항(OpenAI·FLUX.2·Redis/RQ·pgvector·Kubernetes)은 [증거 색인](docs/evidence/README.md)과 `docker-compose*.yml`에 있습니다.

Final portfolio target: a production-grade Agentic RAG workflow for
small-business ad generation. The current multimodal ad workflow remains the
business domain; the next architecture layer is a typed graph control plane for
retrieval, tool orchestration, guardrails, approval, streaming, eval, trace, and
deployment evidence.

## Problem

Small business owners often need SNS banners, menu images, and promotion copy, but design tools and prompt engineering add friction. A raw image-generation model also tends to distort Korean text, so the service separates visual generation from Korean text rendering.

## What The Demo Does

1. Choose a demo sample or enter a product manually in Streamlit.
2. Generate three Korean ad-copy options through FastAPI.
3. Generate one representative ad visual through the selected image backend.
4. Optionally add a concise revision request such as premium tone, discount emphasis, or shorter copy.
5. Render headline, price, and CTA with a PIL overlay.
6. Download the finished PNG banner.

## 검증 범위 (한눈에)

| 층 | 현재 상태 | 근거 |
|---|---|---|
| 결정형 한글 오버레이·배너 생성 | 통과 (로컬, 키 없이) | `pytest -q`, `scripts/build_demo_gallery.py` |
| 마케팅 가이드 검색·pgvector | 10-sample 셋에서 category hit rate 1.00, pgvector hybrid precision 1.00 | [rag-baseline](docs/evidence/rag-baseline.md) · [pgvector-retrieval](docs/evidence/pgvector-retrieval.md) |
| Agentic RAG 컨트롤 플레인 | 로컬 1차 게이트: 승인 체크포인트 8개, worker 체크포인트 9개, SSE/WebSocket 9 이벤트, SQLite replay 9 체크포인트 | [agentic-rag-graph](docs/evidence/agentic-rag-graph.md) · [streaming](docs/evidence/agentic-rag-streaming.md) |
| 평가·가드레일 | golden 13케이스에서 faithfulness·relevancy·context precision/recall 모두 1.00, promptfoo 9 assertions 0 failures, CI 단계로 연결 | [agentic-rag-eval-guardrail](docs/evidence/agentic-rag-eval-guardrail.md) |
| 배포 증거 | Docker Compose 스모크, Redis/RQ 작업 경로, Postgres 히스토리(민감정보 제거), Kustomize + `kind` 스모크(`/generate` 통과) | [증거 색인](docs/evidence/README.md) |
| **프로바이더 이미지 편집 품질** | **증명 안 됨** — 최신 `gpt-image-2` canary는 비용·ROI·텍스트 검사는 통과했지만 지연 30초 초과로 실패 | [openai-image-edit-preservation](docs/evidence/openai-image-edit-preservation.md) |

<details>
<summary>전체 검증 목록과 남은 구멍 (펼치기)</summary>

Verified:

- Deterministic Korean overlay and demo banner generation.
- Curated marketing retrieval eval, offline chunking comparison, and a measured
  pgvector storage/query lane.
- Offline LangGraph control-plane first gate with typed state, conditional
  HITL routing, local tool-suite node, keyword retrieval, citations, checkpoint
  evidence, local mock worker execution, redacted cited ad package summary,
  retry/reflection test coverage, and redacted summary artifact.
- Local Agentic RAG tool-suite first gate with document retrieval, local
  web-search snapshot, allowlisted SQLite SQL query, in-process internal API
  policy preview, and FastMCP package import/tool-call smoke.
- FastAPI async SSE run-streaming and local SQLite replay first gate for the
  Agentic RAG control plane, with node progress events through the local mock
  worker and redacted event/replay payloads.
- Local WebSocket bidirectional approval first gate for approval-routed runs,
  with in-stream reviewer decision, redacted `approval_completed` event, and
  in-process post-approval worker resume.
- Local HITL approval API first gate for approval-routed runs, with redacted
  reviewer/comment hashes, in-process post-approval worker resume, and no
  persistent audit-retention claim.
- Local redacted SQLite cross-process resume first gate for mock approval runs,
  with pending in-memory context cleared before approval and no raw inputs
  committed.
- Local Streamlit reviewer approval UI first gate for approval-routed runs,
  with replay-backed pending state, redacted reviewer/comment hashes, and no
  paid API calls.
- Agentic RAG retention boundary policy for replay, approval, resume, and trace
  payloads, including a deployment trace retention contract that allows only
  redacted node/status/latency/tool/error/cost attributes and keeps durable raw
  request storage, live-provider cross-process resume, external backend
  selection, and production customer trace capture behind explicit user
  decision.
- Local OpenInference trace first gate for Agentic RAG graph nodes, with
  redacted span attributes and API stream tracer wiring.
- Local Agentic RAG run-metrics first gate for latency, mock token/cost,
  tool-call success/failure, failed-run analysis, and redacted graceful
  fallback summary.
- Reviewer-facing offline Agentic RAG eval report that consolidates golden
  eval, retrieval, chunking, pgvector, promptfoo, and guardrail evidence.
- Final readiness audit that maps the portfolio goal to 9 capability
  categories, separates local first gates from user-gated production work, and
  keeps provider-quality image editing in the `not_claimed` boundary while
  checking evidence-index coverage, CI gate wiring, and committed artifact
  freshness.
- No-external-call Agentic RAG pending decision register that lists the 9
  user-gated items, approval reasons, no-claim boundaries, and next evidence
  artifacts.
- Demo video storyboard with an 8-shot, 180-second recording plan that references
  committed reviewer assets and keeps provider-quality image editing unproven.
- Offline text-contamination proxy calibration for the provider-quality gate,
  keeping dark non-text texture below threshold while preserving a dense
  rendered-text negative case.
- Local Agentic RAG eval gates: deterministic Ragas-compatible proxy metrics,
  real promptfoo package smoke, and a final readiness audit, with GitHub
  Actions CI steps for all three paths.
- AI agent team operating model with main-writer ownership, read-only scouts,
  task-lock template, lane fast gates, and paid-provider tripwires.
- Docker Compose smoke, Redis/RQ job path, redacted Postgres history, and
  local AgentOps trace evidence.
- Kubernetes manifests that render through Kustomize with probes, ingress, HPA,
  Triton, Streamlit, and AgentOps overlays, plus a live `kind` smoke that
  applied the base stack, synced Triton models, reached pod readiness, and
  passed full API `/generate`.

Known gaps:

- Paid OpenAI image-edit provider gates have failed; the deterministic
  preservation path and offline visual proxy pass, but provider-quality image
  editing is not proven. The latest paid canary passed ROI and script cost
  checks plus the post-calibration text proxy, but failed latency. The offline
  provider visual review first gate records the reviewer rubric without
  upgrading that result into a provider-quality claim.
- Agentic RAG is still at first-gate maturity. Local SQLite checkpointing,
  SSE/WebSocket streaming, graph tracing, local tool-suite orchestration, and a
  local eval/guardrail plus promptfoo package gate are proven, and reviewer
  approval UI plus in-process post-approval worker resume, mock-only redacted
  SQLite cross-process resume, and bidirectional WebSocket approval have local
  first gates, and the retention boundary plus live web search, production DB
  access/audit policy, and MCP remote client auth contract first gates are
  recorded. Live web search provider smoke, credentialed production DB
  connection/audit-retention smoke, production MCP auth provider selection and
  remote client smoke, live-provider cross-process resume, approved production
  storage, external trace backend selection/production customer trace capture,
  and Ragas live evaluator execution are still pending; the pending decision
  register centralizes their approval reasons and next evidence artifacts.
- Current eval sets are demo-scale and need a larger real/product-like scenario
  matrix before broader quality claims.

</details>

## Core Features

- Upload-centered Streamlit Studio UI
- Three reusable demo scenarios
- Korean copy candidates
- Mock Product Analysis by default, with an opt-in OpenAI vision analyzer
- Deterministic Korean banner overlay
- Concise revision-request field for regenerated variants
- Downloadable finished banner
- Backend adapter slots for mock, OpenAI, and FLUX.2
- JSONL generation logging

## Architecture

![Dessert Ad Studio architecture](docs/evidence/assets/architecture.svg)

The core service boundary is FastAPI. Streamlit is the reviewer-facing upload
studio, while retrieval, product analysis, copy/image generation, deterministic
Korean overlay, async state, tracing, evals, and deployment evidence are kept as
separate verifiable layers.

```mermaid
flowchart LR
  ui["Streamlit 스튜디오<br/>업로드 · 수정 요청 · 다운로드"] --> api["FastAPI<br/>POST /generate"]
  api --> graph["LangGraph 컨트롤 플레인<br/>typed state · 승인 · 재개"]
  graph --> ret["마케팅 가이드 검색<br/>키워드 / pgvector"]
  graph --> tools["로컬 도구 스위트<br/>문서검색 · SQL · 내부 API"]
  graph --> copy["광고 문구<br/>mock / OpenAI"]
  graph --> img["이미지 생성<br/>mock / OpenAI / FLUX.2"]
  copy --> overlay["결정형 한글 오버레이<br/>PIL"]
  img --> overlay
  overlay --> out["배너 PNG"]
  graph --> obs["trace · run metrics<br/>redacted"]
  graph --> gates["eval 게이트<br/>golden · promptfoo · guardrail"]
```

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run the API:

```bash
uvicorn api.main:app --reload --port 8000
```

## Optional A2A Interoperability Spike

The API exposes a narrow A2A-compatible surface for portfolio interoperability evidence.
It does not replace the normal REST API or the Streamlit UI.

Discovery:

```text
GET /.well-known/agent-card.json
```

Task execution:

```text
POST /message:send
Content-Type: application/a2a+json
```

The supported skill is `generate_ad_banner`. The first message part must contain a JSON
`data` object using the same fields as `POST /generate`.

Run a local smoke test after starting the API:

```bash
python scripts/a2a_smoke.py --base-url http://127.0.0.1:8000
```

Use A2A when another agent needs to discover and call Dessert Ad Studio as a remote
agent capability. Use the normal REST API for app/frontend calls. FastMCP now has
a local server at `mcp_servers/dessert_ad_studio_server.py` with package
import/tool-call smoke coverage and a loopback-only `streamable-http`
transport/auth boundary plus a remote client auth contract; production auth
provider selection and remote client smoke remain pending.

Run Streamlit:

```bash
streamlit run app/streamlit_app.py
```

Open:

```text
http://localhost:8501
```

The default mock backends work without API keys.

## Demo Scenarios

The Streamlit `데모 샘플` selector includes:

| Scenario | Product | Platform | Goal |
| --- | --- | --- | --- |
| Dessert cafe | 딸기 크림 크루아상 | Instagram feed | New menu launch |
| Bakery | 말차 푸딩 | Instagram story | Seasonal event |
| Flower shop | 봄 플라워 박스 | Smartstore thumbnail | Reservation discount |

Generated assets are written to:

```text
outputs/
outputs/streamlit-banners/
logs/generations.jsonl
```

## Configuration

Copy `.env.example` to `.env` and edit local values. Do not commit `.env`.

| Variable | Values | Default |
| --- | --- | --- |
| `COPY_BACKEND` | `mock`, `openai` | `mock` |
| `PRODUCT_ANALYSIS_BACKEND` | `mock`, `openai` | `mock` |
| `IMAGE_BACKEND` | `mock`, `openai`, `flux2` | `mock` |
| `COPY_MODEL_ID` | any chat model id | `gpt-5.4-mini` |
| `PRODUCT_ANALYSIS_MODEL_ID` | any vision-capable Responses model id | `gpt-5.4-mini` |
| `IMAGE_MODEL_ID` | any GPT image model id | `gpt-image-1-mini` |
| `IMAGE_QUALITY` | `low`, `medium`, `high` | `low` |
| `OPENAI_MAX_ESTIMATED_COST_USD` | optional per-run smoke budget | unset |
| `OPENAI_COPY_INPUT_USD_PER_1M_TOKENS` | optional text input price override | unset |
| `OPENAI_COPY_OUTPUT_USD_PER_1M_TOKENS` | optional text output price override | unset |
| `OPENAI_IMAGE_USD_PER_1M_TOKENS` | optional image token price override | unset |

Real OpenAI backends need `OPENAI_API_KEY` in `.env`.
`PRODUCT_ANALYSIS_BACKEND=openai` sends the product request and optional
reference image to OpenAI through the Responses API with structured output and
`store=False`.

Uploading a reference image in Streamlit switches the OpenAI image backend from text-to-image to edit mode. The `flux2` backend is text-to-image only for now: uploading a reference image with it returns a 400 instead of silently ignoring the photo.

## Tests

```bash
pytest -q
ruff check .
```

## Portfolio Evidence

The senior-review path is collected in
[`docs/evidence/README.md`](docs/evidence/README.md): retrieval evals,
pgvector comparison, async job/history hardening, OTEL/Phoenix traces,
workflow failure reports, Kubernetes render evidence, and OpenAI product
analysis evals. The reviewer-visible result gallery is
[`docs/evidence/demo-gallery.md`](docs/evidence/demo-gallery.md), with
committed PNG banners under
[`docs/evidence/assets/demo-gallery/`](docs/evidence/assets/demo-gallery/).
The Streamlit reviewer flow screenshots are in
[`docs/evidence/streamlit-reviewer-flow.md`](docs/evidence/streamlit-reviewer-flow.md).
Real-sample deterministic preservation evidence is in
[`docs/evidence/real-sample-preservation.md`](docs/evidence/real-sample-preservation.md).
The paid OpenAI image-edit preservation failures and the strengthened
provider-quality gate definition are documented in
[`docs/evidence/openai-image-edit-preservation.md`](docs/evidence/openai-image-edit-preservation.md).
The README architecture image is
[`docs/evidence/assets/architecture.svg`](docs/evidence/assets/architecture.svg).

Rebuild the deterministic gallery:

```bash
python scripts/build_demo_gallery.py --date 2026-06-16
```

Manual smoke:

```bash
python scripts/openai_smoke.py                      # copy + text-to-image
python scripts/openai_smoke.py my_product_photo.jpg # copy + reference edit
python scripts/flux2_smoke.py                       # needs [image] deps
```

## AgentOps Evidence

Run deterministic local evals over the bundled demo samples:

```bash
python scripts/eval_demo_samples.py --output docs/evidence/workflow-eval-summary.json
```

Run a local console trace smoke:

```bash
WORKFLOW_TRACING=otel WORKFLOW_TRACE_EXPORT=console python scripts/otel_trace_smoke.py
```

Run Phoenix locally through the optional compose override:

```bash
python scripts/export_template_scorer_onnx.py
docker compose -f docker-compose.yml -f docker-compose.agentops.yml up --build
```

In another shell, trigger a workflow span through the API smoke. Keep the
default generate step enabled for Phoenix evidence:

```bash
python scripts/api_smoke.py --base-url http://127.0.0.1:8080
```

Open:

```text
Phoenix: http://localhost:6006
```

The override sends API workflow spans to Phoenix through OTLP HTTP at
`http://phoenix:6006/v1/traces`; look for `dessert-ad-studio-api` spans after
the smoke request. Phoenix remains optional; normal local evals, REST calls, and
Streamlit usage do not require it.

## Docker Compose Demo

Generate the ONNX model before starting Triton:

```bash
python scripts/export_template_scorer_onnx.py
docker compose up --build
```

To use `openai` backends in the compose demo, put `OPENAI_API_KEY` and backend overrides in `.env` beside `docker-compose.yml`.

Open:

```text
Streamlit: http://localhost:8501
FastAPI:   http://localhost:8080
Triton:    http://localhost:8000
```

## Kubernetes Deployability Evidence

Kubernetes manifests live under `deploy/k8s`:

```bash
kubectl kustomize deploy/k8s/base
kubectl kustomize deploy/k8s/overlays/gpu
kubectl kustomize deploy/k8s/overlays/agentops
```

The base stack includes FastAPI, Streamlit, Triton, PVCs, NGINX Ingress, health
probes, resource requests/limits, and API HPA. Live `kind` evidence now covers
base apply, Triton model PVC sync, `api`/`app`/`triton` readiness, API
port-forward, and full `/generate` smoke. The AgentOps overlay routes API
workflow traces through OpenTelemetry Collector to Phoenix.

Evidence:

```text
docs/evidence/k8s-deployment.md
```

## Advanced GPU / FLUX.2 Validation

On an NVIDIA GPU machine, start only the API service with the GPU overlay:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d --no-deps api
```

The overlay installs `[image]` extras, switches `IMAGE_BACKEND=flux2`, and sets `REQUIRE_TRITON=0` so template scoring falls back to the local scorer. The first request downloads model weights into the `hf-cache` volume.

Full VM procedure:

```text
docs/runbooks/gcp-flux2-validation.md
```

## Roadmap

1. Extend the Agentic RAG control plane from local graph/tool-suite/SSE/WebSocket/SQLite/replay/trace/run-metrics/reviewer-approval/resume plus mock-only redacted cross-process resume, bidirectional approval, retention-boundary, deployment trace retention contract, live web search runtime policy, and production DB access/audit policy first gates to live web search provider smoke if approved, live-provider cross-process resume, credentialed production DB smoke if approved, approved production storage, and external trace backend/customer-traffic capture if approved.
2. Add Ragas live evaluator execution only after paid eval approval and trace/result payload review.
3. Decide the paid image-edit latency strategy: keep the 30s production-style threshold and leave provider-quality unproven, relax the portfolio evidence threshold with explicit rationale, or try a different model/quality before any full three-sample paid gate.
4. Expand provider visual review from the current offline first gate to a
   latency-resolved full paid gate before claiming provider-quality image
   editing.
5. Select MCP production auth provider and run a remote client transport/auth smoke before claiming production MCP operation.

The current user-gated pending list is tracked in
[`docs/evidence/agentic-rag-decision-register.md`](docs/evidence/agentic-rag-decision-register.md).

FastMCP is still a thin wrapper, not the core product path. The current server
exposes local `search_marketing_guides`, `query_template_policy`, and
`preview_generation_policy` tools with a loopback-only `streamable-http`
boundary plus a remote client auth contract; production MCP auth provider and
remote client smoke remain pending.
