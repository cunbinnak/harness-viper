---
name: ref-backend-config
description: >
  Reference patterns cho backend service configuration và scaffold — application.yml (Spring Boot 4.x),
  profiles (local/dev/sit/prod), env var binding, secrets management (Azure Key Vault),
  Spring Security OAuth2 Resource Server (JWT), database connection pooling (HikariCP),
  Kafka consumer/producer config, Redis cache config, Temporal workflow client config,
  observability config, Gradle setup, Dockerfile (multi-stage), .gitignore.
  Consult khi scaffold target backend mới hoặc khi cần config pattern cụ thể.
---

# Reference — Backend Config Patterns

> Situational ref cho stack-spring-boot — load khi target backend cần config pattern cụ thể.
> Config patterns cho backend service. Consult khi scaffold target backend mới hoặc cần config cụ thể (`build.md` Bước 3 nêu khi nào nạp).

> **Version = `docs/TECHSTACK.md` + ADR CHỐT (nguồn sự thật); skill này chỉ THAM CHIẾU.** Mẫu dưới cho **Spring Boot 4.1** (bản đang được hỗ trợ, 9/2026). Dòng **3.x đã EOL 30/6/2026** (bản OSS cuối 3.5.16) — chỉ dùng khi bảo trì codebase cũ, KHÔNG chọn cho dự án mới. Nâng 3.x→4.x là **major, KHÔNG phải đổi số**: Jackson 2→3 (đổi groupId/annotation), `@MockBean`/`@SpyBean`→`@MockitoBean`/`@MockitoSpyBean`, vài property đổi tên → chạy `spring-boot-properties-migrator` dò, gỡ Undertow/JUnit4. Java baseline vẫn **21**.

---

## 1. Config File Structure

### Spring Boot 4.1 (e.g. Spring Boot)

```yaml
# application.yml — base config
spring:
  application:
    name: ${SPRING_APPLICATION_NAME:<name>-service}
  profiles:
    active: ${SPRING_PROFILES_ACTIVE}

server:
  port: ${SERVER_PORT:<port>}
  servlet:
    context-path: ${CONTEXT_PATH:/<name>}

# Profile-specific overrides
---
spring:
  config:
    activate:
      on-profile: local
  datasource:
    url: jdbc:postgresql://${DB_HOST:localhost}:${DB_PORT:5432}/${DB_NAME:<name>_service}
    username: ${DB_USER:<name>}
    password: ${DB_PASSWORD:dev_password}
```

### Node.js 22 (e.g. Node.js + TypeScript)

```typescript
// src/config/index.ts
import { z } from 'zod';

const schema = z.object({
  NODE_ENV: z.enum(['local', 'dev', 'sit', 'prod']).default('local'),
  PORT: z.coerce.number().default(<port>),
  UPSTREAM_<SERVICE>_URL: z.string().url(),
  REDIS_URL: z.string().url().default('redis://localhost:6379'),
});

export const config = schema.parse(process.env);
```

## 2. Profile Strategy

| Profile | Purpose |
|---|---|
| `local` | Developer machine — Compose stack per `infra-local-dev` skill |
| `dev` | Shared dev environment — cloud-hosted, ephemeral data |
| `sit` | System Integration Test — production-like, managed services |
| `prod` | Production — hardened, managed services |

**Profile files bắt buộc** — mỗi service PHẢI có đủ:

```
src/main/resources/
├── application.yml          ← base (shared defaults)
├── application-dev.yml      ← dev env overrides
├── application-sit.yml      ← SIT env overrides
└── application-prod.yml     ← prod env overrides
```

Mỗi profile file override env-specific values: DB URL, secrets ref, log level, feature flags, Kafka bootstrap, cache TTL. KHÔNG để tất cả config trong `application.yml` base rồi chỉ dùng env var — mỗi môi trường phải có file riêng để dễ review và audit.

> **Bắt buộc:** target backend phải có **base `application.yml` + ≥1 file `application-<dev|sit|prod>.{yml,properties}`**. Scaffold chỉ base (thiếu profile) là thiếu — bổ sung trước khi qua `/verify`.

Default profile resolution:
- Local developer: KHÔNG fallback — đặt `SPRING_PROFILES_ACTIVE=local` qua compose/.env (SECURITY §4)
- CI/dev: env var `SPRING_PROFILES_ACTIVE=dev`
- SIT: env var `SPRING_PROFILES_ACTIVE=sit`
- Production: env var `SPRING_PROFILES_ACTIVE=prod`

## 3. Environment Variable Conventions

```bash
# Service identity
SPRING_APPLICATION_NAME=<name>-service
SPRING_PROFILES_ACTIVE=local
CONTEXT_PATH=/<name>          # API gateway route prefix — mỗi target có path riêng

# Database
DB_HOST=postgres               # hostname trong compose network
DB_PORT=5432
DB_NAME=<name>_service
DB_USER=<name>
DB_PASSWORD=<secret-ref-or-env>

# Cache (if applicable)
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=<secret-ref>

# Message broker (if applicable)
KAFKA_BOOTSTRAP_SERVERS=kafka:9092
KAFKA_CONSUMER_GROUP_ID=<name>-service-consumer

# OIDC (if applicable)
OIDC_ISSUER_URI=http://keycloak:8080/realms/<realm>
OIDC_CLIENT_ID=<name>-service
OIDC_CLIENT_SECRET=<secret-ref>
```

## 4. Secrets Manager Integration

### Pattern: Config refs → resolver

```yaml
# Config declares refs, not values
datasource:
  password: ${DB_PASSWORD_REF:secret://<secrets-manager-path>/db-password}

oidc:
  client-secret: ${OIDC_SECRET_REF:secret://<secrets-manager-path>/oidc-client-secret}
```

### Secrets Manager options

| Manager | When to use |
|---|---|
| Azure Key Vault (e.g. AWS Secrets Manager) | Production AWS deployment |
| HashiCorp Vault | Multi-cloud or on-prem |
| Kubernetes Secrets | Standalone K8s với sealed-secrets |
| `.env` files (dev only) | Local development (Compose stack) |

## 5. Connection Pooling

### Database (e.g. HikariCP for Java)

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: ${DB_POOL_MAX_SIZE:10}
      minimum-idle: ${DB_POOL_MIN_IDLE:2}
      connection-timeout: ${DB_CONN_TIMEOUT_MS:30000}
      idle-timeout: ${DB_IDLE_TIMEOUT_MS:600000}
      max-lifetime: ${DB_MAX_LIFETIME_MS:1800000}
```

Size based on: `(max concurrent requests) / (services per DB)` + buffer.

### JPA / Hibernate batch write (bắt buộc khi dùng `saveAll()`)

```yaml
spring:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        dialect: org.hibernate.dialect.PostgreSQLDialect
        jdbc:
          batch_size: 50        # thiếu config này saveAll() vẫn gửi N INSERT riêng lẻ
        order_inserts: true     # group INSERT by entity type để batch hiệu quả
        order_updates: true
        default_schema: ${DB_SCHEMA:<name>}
```

### HTTP Client

```yaml
http-client:
  connect-timeout-ms: 5000
  read-timeout-ms: 10000
  max-connections: 50
  max-connections-per-host: 10
```

## 6. Kafka Config

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS:kafka:9092}
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all               # wait for all in-sync replicas — at-least-once guarantee
      retries: 3
      properties:
        enable.idempotence: true
    consumer:
      group-id: ${KAFKA_CONSUMER_GROUP_ID:<name>-consumer}
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: manual        # manual ack — consumer controls offset commit
```

```bash
# Env vars
KAFKA_BOOTSTRAP_SERVERS=kafka:9092
KAFKA_CONSUMER_GROUP_ID=<name>-consumer
```

## 7. Observability Config

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,info,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
      env: ${spring.profiles.active}

logging:
  pattern:
    console: '%d{ISO8601} [%thread] %-5level %logger{36} [traceId=%X{traceId}] - %msg%n'
```

## 8. Forbidden Actions

- KHÔNG hardcode secrets trong config files
- KHÔNG commit `.env` với real production values (use `.env.example` template)
- KHÔNG check credentials vào git (use `.gitignore`)
- KHÔNG set production defaults without env var override path
- KHÔNG ignore profile activation logic

## 9. Build tool setup (Gradle = default)

> **Build tool do ADR `tech-stack` CHỐT** (Maven hoặc Gradle). Mẫu dưới là **Gradle (default harness)**. Nếu ADR chọn **Maven** → dùng `pom.xml` với cùng plugin/dependency tương đương (spring-boot-starter-*, jacoco, test scope…); KHÔNG dùng `build.gradle`. Dev theo đúng build tool ADR chốt, không tự đổi.

```groovy
// build.gradle — Groovy DSL (KHÔNG build.gradle.kts)
plugins {
    id 'org.springframework.boot' version '4.1.1'
    id 'io.spring.dependency-management' version '1.1.7'
    id 'java'
    id 'jacoco'
    id 'pmd'      // plugin có sẵn của Gradle — `check` tự chạy pmdMain: convention máy chặn (stack-spring-boot §3), đọc cú pháp nên KHÔNG phụ thuộc gốc package
}

group = 'com.<org>'
sourceCompatibility = '21'

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springdoc:springdoc-openapi-starter-webmvc-ui:3.0.1'  // springdoc 3.x cho Spring Boot 4.x (Boot 3.x dùng 2.6.x). OpenAPI — BẮT BUỘC: /v3/api-docs cho phép /verify so endpoint runtime vs docs/arch/{name}.md §3 API; KHÔNG disable ở profile local/dev
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.kafka:spring-kafka'
    implementation 'org.flywaydb:flyway-core'
    implementation 'org.flywaydb:flyway-database-postgresql'
    implementation 'org.postgresql:postgresql'
    implementation 'org.mapstruct:mapstruct:1.5.5.Final'
    compileOnly 'org.projectlombok:lombok'
    annotationProcessor 'org.projectlombok:lombok'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.5.5.Final'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.testcontainers:kafka'
    // ArchUnit — enforce layer/package rule bằng test (xem ref-backend-pattern §7.5)
    testImplementation 'com.tngtech.archunit:archunit-junit5:1.3.0'
    // BẮT BUỘC cho JUnit 5 Platform
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

jacocoTestCoverageVerification {
    violationRules {
        rule { limit { minimum = 0.80 } }
    }
}
check.dependsOn jacocoTestCoverageVerification

pmd {
    toolVersion = '7.7.0'
    ruleSetFiles = files('config/pmd/ruleset.xml')
    ruleSets = []                 // chỉ dùng ruleset của khung, không bộ mặc định
    consoleOutput = true
    ignoreFailures = false        // vi phạm = `check` ĐỎ ngay ở BUILD. Dự án đang chạy có nợ cũ → xem ghi chú baseline dưới
}
tasks.named('pmdTest') { enabled = false }
```

`config/pmd/ruleset.xml` (commit cùng scaffold):
```xml
<?xml version="1.0"?>
<ruleset name="harness-java" xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0 https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
  <description>Convention đo được của stack-spring-boot §3 — máy chặn, review không phải phán</description>
  <rule ref="category/java/codestyle.xml/UnnecessaryFullyQualifiedName"/>  <!-- không FQCN inline -->
  <rule ref="category/java/codestyle.xml/UseExplicitTypes"/>               <!-- không var -->
  <rule ref="category/java/codestyle.xml/UnnecessaryImport"/>
</ruleset>
```
> Luật cây/package/tầng (entity, repository, scheduler, enum, *Impl có interface, query ngoài repository, gọi chéo module) do **ArchUnit** chặn (`ref-backend-pattern §7.5`); wildcard import · `"X".equals` · map tay 1-1 vẫn soi bằng lệnh ở `review-backend §3`.
> **Baseline cho dự án đang chạy** (bật PMD/ArchUnit lần đầu mà đỏ hàng loạt): KHÔNG tắt luật, KHÔNG xoá rule. Ghi 1 dòng `DECISIONS` (số vi phạm lúc bật + wave trả nợ) → PMD tạm `ignoreFailures = true`, ArchUnit dùng `FreezingArchRule` → `capture_proof.py` đếm vi phạm toàn code mỗi wave, gate báo khi số đếm TĂNG (nợ không được phình). Trả hết nợ → bật lại `ignoreFailures = false`.

> Gradle wrapper PHẢI commit: `gradle wrapper --gradle-version 8.7`

> **OpenAPI/Swagger BẮT BUỘC khi scaffold backend**: `springdoc-openapi-starter-webmvc-ui` (đã liệt kê) tự expose `/v3/api-docs` + `/swagger-ui.html` từ annotation controller — contract khớp `docs/arch/{name}.md §3 API`. Config tối thiểu `application.yml`:
> ```yaml
> springdoc:
>   api-docs.path: /v3/api-docs
>   swagger-ui.path: /swagger-ui.html
> ```
> Production cân nhắc tắt `swagger-ui` qua profile.

## 10. Spring Security — OAuth2 Resource Server

> SecurityConfig đầy đủ (filterChain, JWT converter, TenantContextFilter, HMAC, SpEL sandbox) → xem `docs/SECURITY.md` + `stack-spring-boot §review` (baseline + forbidden patterns)

Config `application.yml`:
```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          jwk-set-uri: ${JWKS_URI}
```

## 11. Dockerfile

```dockerfile
FROM eclipse-temurin:21-jdk-alpine AS builder
WORKDIR /app
COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle
RUN ./gradlew dependencies --no-daemon -q
COPY src ./src
RUN ./gradlew bootJar --no-daemon -x test && \
    find build/libs -name '*.jar' ! -name '*plain*' -exec cp {} build/libs/app.jar \;

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
RUN addgroup -S appgroup && adduser -S appuser -G appgroup
COPY --from=builder /app/build/libs/app.jar app.jar
USER appuser
EXPOSE ${SERVER_PORT:-8080}
ENTRYPOINT ["java", "-jar", "app.jar"]
```

> Hoặc tắt plain jar trong `build.gradle` (`jar { enabled = false }`) thay vì rename.

## 11.1 RSA Key Generation (optional — chỉ khi service cần load key từ file)

```bash
# infra/scripts/generate-keys.sh — chạy một lần trước docker compose up
#!/bin/sh
set -e
DIR="$(dirname "$0")/../keys"
mkdir -p "$DIR"
[ -f "$DIR/jwt-private.pem" ] && echo "Keys exist." && exit 0
openssl genrsa -out "$DIR/jwt-private.pem" 2048
openssl rsa -in "$DIR/jwt-private.pem" -pubout -out "$DIR/jwt-public.pem"
```

docker-compose mount:
```yaml
volumes:
  - ./keys/jwt-private.pem:/app/keys/jwt-private.pem:ro
  - ./keys/jwt-public.pem:/app/keys/jwt-public.pem:ro
```

`.gitignore`: thêm `infra/keys/` và `*.pem`.

## 12. .gitignore

```gitignore
build/
.gradle/
*.class
!gradle/wrapper/gradle-wrapper.jar
.idea/
*.iml
.vscode/
.env
.env.local
application-local.yml
application-secrets.yml
*.log
logs/
```

## Change Log

| Date | Summary |
|---|---|
| 2026-05-02 | Initial backend-config reference skill |
| 2026-05-07 | Add §11 Gradle, §12 Spring Security OAuth2, §13 Dockerfile, §14 .gitignore (số mục sau này được đánh lại: xem dòng 2026-10-23) |
| 2026-10-23 | Đánh lại số mục cho liền (trước đây nhảy từ 7 sang 10): Forbidden = §8, Build tool = §9, Spring Security = §10, Dockerfile = §11, .gitignore = §12. Sửa trỏ "stack-spring-boot §situational" thành build.md Bước 3 |
| 2026-09-22 | Bump Boot 3.4→4.1 (plugin 4.1.1 · dep-mgmt 1.1.7 · springdoc 3.0.1); reframe version = TECHSTACK/ADR SoT; ghi chú 3.x EOL + delta migration (Jackson 3 · @MockitoBean · properties-migrator) |
