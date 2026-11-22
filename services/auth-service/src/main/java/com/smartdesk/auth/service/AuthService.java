package com.smartdesk.auth.service;

import com.smartdesk.auth.api.AuthResponse;
import com.smartdesk.auth.api.LoginRequest;
import com.smartdesk.auth.api.RegisterRequest;
import com.smartdesk.auth.api.UserResponse;
import com.smartdesk.auth.domain.User;
import com.smartdesk.auth.domain.UserRepository;
import com.smartdesk.auth.error.ApiException;
import com.smartdesk.common.security.JwtService;
import com.smartdesk.common.security.JwtUser;
import com.smartdesk.common.security.Role;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class AuthService {

    private final UserRepository users;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;

    public AuthService(UserRepository users, PasswordEncoder passwordEncoder, JwtService jwtService) {
        this.users = users;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
    }

    @Transactional
    public AuthResponse register(RegisterRequest request) {
        String email = request.email().trim().toLowerCase();
        if (users.existsByEmailIgnoreCase(email)) {
            throw ApiException.conflict("Un compte existe déjà pour cet email");
        }
        User user = new User();
        user.setId(UUID.randomUUID());
        user.setEmail(email);
        user.setPasswordHash(passwordEncoder.encode(request.password()));
        user.setFullName(request.fullName().trim());
        user.setDepartment(request.department());
        user.setRole(Role.COLLABORATOR);
        user.setActive(true);
        user.setCreatedAt(Instant.now());
        users.save(user);
        return toAuthResponse(user);
    }

    @Transactional(readOnly = true)
    public AuthResponse login(LoginRequest request) {
        User user = users.findByEmailIgnoreCase(request.email().trim())
                .orElseThrow(() -> ApiException.unauthorized("Identifiants invalides"));
        if (!passwordEncoder.matches(request.password(), user.getPasswordHash())) {
            throw ApiException.unauthorized("Identifiants invalides");
        }
        if (!user.isActive()) {
            throw ApiException.forbidden("Ce compte est désactivé");
        }
        return toAuthResponse(user);
    }

    private AuthResponse toAuthResponse(User user) {
        JwtUser jwtUser = new JwtUser(user.getId(), user.getEmail(), user.getFullName(),
                user.getRole(), user.getDepartment());
        String token = jwtService.generateToken(jwtUser);
        return new AuthResponse(token, "Bearer", jwtService.getTtlSeconds(), UserResponse.from(user));
    }
}
