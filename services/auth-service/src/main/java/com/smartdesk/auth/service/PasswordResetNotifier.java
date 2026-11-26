package com.smartdesk.auth.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Service;

import java.time.Duration;

/**
 * Transport du lien de réinitialisation. Le flux métier reste identique quand
 * SMTP n'est pas configuré : le jeton est créé, mais aucun e-mail n'est envoyé
 * (avertissement explicite dans les logs).
 */
@Service
public class PasswordResetNotifier {

    private static final Logger log = LoggerFactory.getLogger(PasswordResetNotifier.class);

    private final ObjectProvider<JavaMailSender> mailSender;

    @Value("${spring.mail.host:}")
    private String mailHost;

    @Value("${app.reset.url-base:http://localhost:3000/#/reset}")
    private String urlBase;

    @Value("${app.reset.from:no-reply@smartdesk.io}")
    private String from;

    public PasswordResetNotifier(ObjectProvider<JavaMailSender> mailSender) {
        this.mailSender = mailSender;
    }

    public boolean send(String recipient, String token) {
        if (mailHost == null || mailHost.isBlank()) {
            log.warn("SMTP non configuré (MAIL_HOST absent) : e-mail de reset non envoyé pour {}", recipient);
            return false;
        }
        JavaMailSender sender = mailSender.getIfAvailable();
        if (sender == null) {
            log.warn("JavaMailSender indisponible : e-mail de reset non envoyé pour {}", recipient);
            return false;
        }

        String link = urlBase + (urlBase.contains("?") ? "&" : "?") + "token=" + token;
        SimpleMailMessage message = new SimpleMailMessage();
        message.setFrom(from);
        message.setTo(recipient);
        message.setSubject("SmartDesk — réinitialisation de votre mot de passe");
        message.setText("""
                Bonjour,

                Une réinitialisation de mot de passe a été demandée pour votre compte SmartDesk.

                Lien valable %d minutes (usage unique) :
                %s

                Si vous n'êtes pas à l'origine de cette demande, ignorez ce message :
                votre mot de passe reste inchangé.

                — L'équipe SmartDesk
                """.formatted(Duration.ofMinutes(30).toMinutes(), link));
        try {
            sender.send(message);
            log.info("E-mail de réinitialisation envoyé à {}", recipient);
            return true;
        } catch (Exception exc) {
            log.error("Échec de l'envoi de l'e-mail de reset à {} : {}", recipient, exc.getMessage());
            return false;
        }
    }
}
