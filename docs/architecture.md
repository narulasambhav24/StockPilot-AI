# Request flow
```mermaid
flowchart TD
 UI[Admin web UI] --> H[Human session]
 H --> P[Command parser]
 H --> F[File validation]
 H --> S[Product service and reports]
 P --> F
 P --> S
 A[External client] --> J[Agent JSON API]
 A --> M[Streamable HTTP MCP]
 M --> K[Agent key verification]
 J --> K
 K --> S
 S --> R[Write permission checks]
 F --> R
 R --> D[(PostgreSQL or local SQLite and audit)]
 S -->|Read queries| D
```
The API mounts the frontend and MCP server. Stock increments use an immediate transaction. Archive preserves historical sales. Bulk files commit together or roll back. A failed tool call cannot bypass service authorization.
