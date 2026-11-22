# Variante légère : copie un jar déjà construit (pas de compilation Maven).
# Utile sur les machines à faibles ressources ; le contexte est le module lui-même.
FROM eclipse-temurin:21-jre-alpine
ARG JAR_FILE=target/app.jar
WORKDIR /app
RUN addgroup -S smartdesk && adduser -S smartdesk -G smartdesk
COPY ${JAR_FILE} /app/app.jar
RUN mkdir -p /data/kb && chown -R smartdesk:smartdesk /app /data/kb
USER smartdesk
ENTRYPOINT ["java", "-Duser.timezone=GMT", "-XX:MaxRAMPercentage=70", "-jar", "/app/app.jar"]
