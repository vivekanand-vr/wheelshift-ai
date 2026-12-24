# Documentation diagrams

Each PNG is rendered from the Graphviz source with the same name in [`src/`](src/). The style matches the diagrams in the wheelshift-backend repository.

| Image | Shows | Used in |
|---|---|---|
| `system-architecture.png` | Components and data flow | README, ARCHITECTURE |
| `request-lifecycle.png` | Authentication, validation, cache and errors | ARCHITECTURE |
| `data-model.png` | Tables and columns the engines read | ARCHITECTURE |
| `caching-strategy.png` | Redis keys, lifetimes, readers and writers | ARCHITECTURE |
| `deployment.png` | Containers, network and ports | ARCHITECTURE |
| `backend-integration.png` | Calls from the backend and the fallback | BACKEND_INTEGRATION |
| `hybrid-ranking.png` | How the engines are combined | HYBRID_RANKING |
| `content-similarity-flow.png` | Steps of the content engine | CONTENT_BASED |
| `content-score.png` | Attributes → similarities → weights → score | CONTENT_BASED |
| `collaborative-flow.png` | Steps of the collaborative engine | COLLABORATIVE_FILTERING |
| `collaborative-example.png` | Worked scoring example | COLLABORATIVE_FILTERING |
| `lead-scoring-model.png` | Six signals and labels | LEAD_SCORING |
| `lead-scoring-flow.png` | Single and batch requests | LEAD_SCORING |
| `inventory-health.png` | Signals, labels and data for inventory health | INVENTORY_HEALTH |

## Regenerating

Graphviz itself is not needed; the script uses a WebAssembly build. The font is Segoe UI, so render on Windows for identical output.

```bash
# once, in any folder outside the repository
npm install @hpcc-js/wasm-graphviz@1 @resvg/resvg-js@2
cp <repo>/docs/images/src/render.mjs .

node render.mjs <repo>/docs/images/src <repo>/docs/images                  # all
node render.mjs <repo>/docs/images/src <repo>/docs/images hybrid-ranking   # one
```

Colours: blue = API or lookup, green = processing or success, yellow = decision or infrastructure code, orange = empty or fallback result, red = error. Dashed lines are optional or exceptional paths. When behaviour changes, update the `.dot` file and render again.
