# Image générique pour les microservices Spring Boot du projet.
# Le module est choisi via les arguments de build SERVICE / JAR_FILE (voir docker-compose.yml).
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY common/pom.xml common/pom.xml
COPY services/auth-service/pom.xml services/auth-service/pom.xml
COPY services/ticket-service/pom.xml services/ticket-service/pom.xml
COPY services/knowledge-base-service/pom.xml services/knowledge-base-service/pom.xml
COPY services/notification-service/pom.xml services/notification-service/pom.xml
COPY services/api-gateway/pom.xml services/api-gateway/pom.xml
RUN mvn -B -q -DskipTests dependency:go-offline || true
COPY common common
COPY services services
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre-alpine
ARG JAR_FILE
WORKDIR /app
RUN addgroup -S smartdesk && adduser -S smartdesk -G smartdesk
COPY --from=build /workspace/${JAR_FILE} /app/app.jar
RUN mkdir -p /data/kb && chown -R smartdesk:smartdesk /app /data/kb
USER smartdesk
ENTRYPOINT ["java", "-Duser.timezone=GMT", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
