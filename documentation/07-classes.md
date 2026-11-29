# 07 — Diagrammes de classes

Les diagrammes présentent les classes **telles qu'elles existent** dans le code. Les
getters/setters sont omis pour la lisibilité ; les champs métier et les relations sont
exhaustifs.

---

## 1. Contexte Identité (`auth-service`)

```mermaid
classDiagram
    class User {
        +UUID id
        +String email
        +String passwordHash
        +String fullName
        +Role role
        +String department
        +boolean active
        +Instant createdAt
    }

    class Role {
        <<enumeration>>
        COLLABORATOR
        AGENT
        ADMIN
    }

    class PasswordResetToken {
        +UUID id
        +UUID userId
        +String tokenHash
        +Instant expiresAt
        +boolean used
    }

    class AuthService {
        +AuthResponse register(RegisterRequest)
        +AuthResponse login(LoginRequest)
    }

    class UserService {
        +UserResponse get(UUID)
        +List~UserResponse~ list()
        +UserResponse updateProfile(UUID, UpdateProfileRequest)
        +UserResponse updateRole(UUID, Role)
        +UserResponse updateActive(UUID, boolean)
        +void delete(UUID, UUID)
        +Map stats()
    }

    class PasswordResetService {
        +PasswordResetResponse request(String)
        +void confirm(String, String)
    }

    class JwtService {
        +String generate(JwtUser)
        +JwtUser parseToken(String)
    }

    User --> Role
    User "1" --> "0..*" PasswordResetToken : possède
    AuthService --> User
    AuthService --> JwtService
    UserService --> User
    PasswordResetService --> PasswordResetToken
    PasswordResetService --> User
```

**Règles encapsulées**

- `passwordHash` n'est jamais renvoyé par l'API.
- `updateRole`, `updateActive`, `delete` vérifient le rôle ADMIN côté contrôleur.
- Le jeton de reset est stocké **haché**, avec expiration et usage unique.

---

## 2. Contexte Tickets (`ticket-service`)

```mermaid
classDiagram
    class Ticket {
        +UUID id
        +String reference
        +String title
        +String description
        +TicketCategory category
        +TicketPriority priority
        +TicketStatus status
        +UUID createdById
        +String createdByName
        +String createdByEmail
        +UUID assignedToId
        +String assignedToName
        +String aiSuggestion
        +String resolutionNote
        +Instant createdAt
        +Instant updatedAt
        +Instant resolvedAt
        +void touch()
    }

    class TicketComment {
        +UUID id
        +UUID ticketId
        +UUID authorId
        +String authorName
        +String content
        +Instant createdAt
    }

    class TicketAttachment {
        +UUID id
        +UUID ticketId
        +String storedName
        +String originalName
        +String contentType
        +long sizeBytes
        +UUID uploadedBy
        +Instant createdAt
    }

    class TicketStatus {
        <<enumeration>>
        OPEN
        IN_PROGRESS
        RESOLVED
        CLOSED
    }

    class TicketPriority {
        <<enumeration>>
        LOW
        MEDIUM
        HIGH
        URGENT
    }

    class TicketCategory {
        <<enumeration>>
        HARDWARE
        SOFTWARE
        NETWORK
        ACCESS
        EMAIL
        OTHER
    }

    class Actor {
        +UUID id
        +String email
        +String name
        +Role role
    }

    class TicketService {
        +TicketResponse create(CreateTicketRequest, Actor)
        +List~TicketResponse~ list(Actor, Status, Priority, String, boolean)
        +TicketResponse get(UUID, Actor)
        +TicketResponse update(UUID, UpdateTicketRequest, Actor)
        +CommentResponse addComment(UUID, String, Actor)
        +CommentResponse updateComment(UUID, UUID, UpdateCommentRequest, Actor)
        +void deleteComment(UUID, UUID, Actor)
        +void delete(UUID, Actor)
        +Map stats()
    }

    class TicketAttachmentService {
        +AttachmentResponse upload(UUID, MultipartFile, Actor)
        +List~AttachmentResponse~ list(UUID, Actor)
        +Downloaded download(UUID, UUID, Actor)
        +void delete(UUID, UUID, Actor)
    }

    class TicketNotifier {
        <<interface>>
        +notify(TicketEvent)
    }

    class HttpTicketNotifier
    class KafkaTicketNotifier

    Ticket --> TicketStatus
    Ticket --> TicketPriority
    Ticket --> TicketCategory
    Ticket "1" --> "0..*" TicketComment : contient
    Ticket "1" --> "0..*" TicketAttachment : possède
    TicketService --> Ticket
    TicketService --> TicketComment
    TicketService --> TicketNotifier
    TicketAttachmentService --> TicketAttachment
    TicketNotifier <|.. HttpTicketNotifier
    TicketNotifier <|.. KafkaTicketNotifier
```

**Décisions**

- La référence `TCK-XXXXXX` est générée côté service, unique, lisible par un humain.
- L'auteur est **déduit des en-têtes** (`Actor`), jamais du corps de la requête.
- Les statuts forment une machine à états contrôlée (voir [03-workflows](03-workflows.md)).
- Les pièces jointes stockent le nom physique (`storedName`) et le nom d'origine.

---

## 3. Contexte Base de connaissances (`knowledge-base-service`)

```mermaid
classDiagram
    class DocumentItem {
        +UUID id
        +String title
        +String category
        +String storedFilename
        +String originalFilename
        +String contentType
        +long sizeBytes
        +UUID uploadedById
        +String uploadedByName
        +DocumentStatus status
        +int chunkCount
        +String embeddingProvider
        +String errorMessage
        +Instant createdAt
        +Instant updatedAt
    }

    class DocumentStatus {
        <<enumeration>>
        PROCESSING
        INDEXED
        FAILED
    }

    class KnowledgeBaseService {
        +DocumentResponse upload(MultipartFile, String, String, Actor)
        +List~DocumentResponse~ list()
        +DocumentResponse get(UUID)
        +DocumentResponse updateMetadata(UUID, UpdateDocumentRequest, Actor)
        +DocumentResponse reindex(UUID, Actor)
        +byte[] download(UUID)
        +void delete(UUID, Actor)
        +Map stats()
    }

    class StorageService {
        +String store(MultipartFile)
        +byte[] load(String)
        +void delete(String)
    }

    class IngestionClient {
        +IngestResult ingest(DocumentItem, byte[])
        +void delete(UUID)
    }

    DocumentItem --> DocumentStatus
    KnowledgeBaseService --> DocumentItem
    KnowledgeBaseService --> StorageService
    KnowledgeBaseService --> IngestionClient
```

**Cycle de statut**

```mermaid
stateDiagram-v2
    [*] --> PROCESSING : upload
    PROCESSING --> INDEXED : ingestion réussie
    PROCESSING --> FAILED : erreur d'extraction ou IA
    FAILED --> PROCESSING : réindexation
    INDEXED --> PROCESSING : réindexation
```

---

## 4. Contexte Notifications (`notification-service`)

```mermaid
classDiagram
    class Notification {
        +UUID id
        +UUID userId
        +String type
        +String title
        +String message
        +UUID ticketId
        +boolean read
        +Instant createdAt
    }

    class NotificationController {
        +NotificationResponse createInternal(String, InternalNotificationRequest)
        +List~NotificationResponse~ list(UUID, int)
        +Map unreadCount(UUID)
        +NotificationResponse markRead(UUID, UUID)
        +Map markAllRead(UUID)
        +void delete(UUID, UUID)
        +void deleteAll(UUID)
    }

    class TicketEventListener {
        +void onTicketEvent(TicketEvent)
    }

    class TicketEvent {
        +UUID eventId
        +UUID userId
        +UUID ticketId
        +String reference
        +String type
        +String title
        +String message
        +Instant occurredAt
    }

    NotificationController --> Notification
    TicketEventListener --> TicketEvent
    TicketEventListener --> Notification : crée avec id = eventId
```

**Idempotence** : `Notification.id` reçoit directement `TicketEvent.eventId`. Un événement
redélivré ne crée pas de doublon.

---

## 5. Service IA — modèle interne

```mermaid
classDiagram
    class Settings {
        +String database_url
        +String ollama_url
        +String llm_provider
        +String rag_strategy
        +boolean query_rewrite_enabled
        +boolean rerank_enabled
        +String rerank_mode
        +int top_k
        +int chunk_size
        +float min_score
    }

    class Chunk {
        +int index
        +String content
    }

    class EmbeddingProvider {
        +String name
        +int dim
        +List embed(List texts)
    }

    class HashingEmbedder
    class OllamaEmbedder

    class QueryRewriter {
        +RewriteResult rewrite(String)
    }

    class RewriteResult {
        +String query
        +List~String~ expansions
        +String method
        +int latency_ms
    }

    class Reranker {
        +List~Hit~ rerank(String, List~Hit~, int)
    }

    class LLMReranker {
        +List~Hit~ rerank(String, List~Hit~, int)
    }

    class LLMGateway {
        +Completion complete(String, List, float, int, boolean, List)
        +Iterator~String~ stream(String, List, float, int)
        +Map breaker_states()
    }

    class Provider {
        <<abstract>>
        +String name
        +String model
        +int priority
        +boolean supports_tools
        +boolean supports_json
        +chat(List) Dict
        +stream(List) Iterator
    }

    class OpenAIProvider
    class OllamaProvider

    class CircuitBreaker {
        +int threshold
        +float open_seconds
        +boolean allow()
        +void record_success()
        +void record_failure()
        +String state
    }

    class Rag {
        +ingest(String, String, String, String, String, bytes)
        +search(String, int, String)
        +advanced_search(String, int, String, String)
        +answer_question(String, String, String, String)
        +stream_answer_question(String, String, String, String) Iterator
    }

    Settings --> EmbeddingProvider
    EmbeddingProvider <|.. HashingEmbedder
    EmbeddingProvider <|.. OllamaEmbedder
    Rag --> EmbeddingProvider
    Rag --> QueryRewriter
    Rag --> LLMReranker
    Rag --> LLMGateway
    Reranker <|.. LLMReranker
    LLMGateway --> Provider
    LLMGateway --> CircuitBreaker
    Provider <|.. OpenAIProvider
    Provider <|.. OllamaProvider
    QueryRewriter --> RewriteResult
```

**Séparation clé**

- `Rag` ne connaît aucun fournisseur : il parle à `LLMGateway`.
- `LLMGateway` ne connaît ni pgvector ni les routes HTTP.
- `EmbeddingProvider` isole le changement de modèle (Ollama vs repli hash).
- `CircuitBreaker` est un état par fournisseur, protégé par un verrou.

---

## 6. Bordure — Gateway

```mermaid
classDiagram
    class JwtAuthenticationFilter {
        +Mono~Void~ filter(ServerWebExchange, GatewayFilterChain)
        +int getOrder()
    }

    class JwtService {
        +JwtUser parseToken(String)
    }

    class JwtUser {
        +UUID id
        +String email
        +String fullName
        +Role role
        +String department
    }

    class SecurityHeaders {
        +String USER_ID
        +String USER_EMAIL
        +String USER_NAME
        +String USER_ROLE
        +String USER_DEPARTMENT
        +String INTERNAL_TOKEN
    }

    JwtAuthenticationFilter --> JwtService
    JwtAuthenticationFilter --> SecurityHeaders
    JwtService --> JwtUser
```

---

## 7. Patrons de conception utilisés

| Patron | Où | Pourquoi |
|---|---|---|
| **API Gateway** | `api-gateway` | Un seul point d'entrée, sécurité centralisée |
| **Database per Service** | 6 bases | Frontières de domaine, migrations indépendantes |
| **Repository** | Spring Data JPA | Découpler le domaine de la persistance |
| **DTO** | `*Request`, `*Response` | Ne jamais exposer les entités |
| **Adapter** | `OpenAIProvider`, `OllamaProvider` | Uniformiser des API différentes |
| **Strategy** | `baseline` / `advanced`, `hybrid` / `llm` / `cross_encoder` | Changer d'algorithme sans changer l'appelant |
| **Circuit Breaker** | Resilience4j + `CircuitBreaker` Python | Éviter d'insister sur une dépendance en panne |
| **Template Method** | `rag.answer_question` / `stream_answer_question` | Même pipeline, sortie différente |
| **Observer / Pub-Sub** | Kafka `ticket-events` | Découpler ticket et notification |
| **Idempotent Consumer** | `eventId` comme clé | Supporter « au moins une fois » |
| **Feature Flag** | `RAG_STRATEGY`, `RAG_RERANK_MODE`, `CACHE_TYPE` | Comparer et dégrader sans redéploiement |
| **Fallback** | extrait documentaire, `hash:1024` | Rester utile en panne |

## 8. Ce que le modèle ne fait pas (volontairement)

- Pas d'héritage profond : les entités sont plates, les compositions explicites.
- Pas de relations JPA inter-services : les identifiants sont des UUID, les jointures
  inter-bases n'existent pas.
- Pas de logique métier dans les contrôleurs : ils traduisent HTTP ↔ service.
- Pas de dépendance du domaine vers le framework dans le service IA : `rag.py` ne connaît
  ni FastAPI ni HTTP.
