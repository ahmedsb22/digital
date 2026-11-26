package com.smartdesk.auth.api;

import com.smartdesk.auth.service.AuthService;
import com.smartdesk.auth.service.PasswordResetService;
import com.smartdesk.auth.service.UserService;
import com.smartdesk.common.security.Role;
import com.smartdesk.common.web.SecurityHeaders;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;
    private final UserService userService;
    private final PasswordResetService passwordResetService;

    public AuthController(AuthService authService, UserService userService,
                          PasswordResetService passwordResetService) {
        this.authService = authService;
        this.userService = userService;
        this.passwordResetService = passwordResetService;
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public AuthResponse register(@Valid @RequestBody RegisterRequest request) {
        return authService.register(request);
    }

    @PostMapping("/login")
    public AuthResponse login(@Valid @RequestBody LoginRequest request) {
        return authService.login(request);
    }

    @PostMapping("/password-reset/request")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public PasswordResetResponse requestPasswordReset(@Valid @RequestBody PasswordResetRequest request) {
        return passwordResetService.request(request.email());
    }

    @PostMapping("/password-reset/confirm")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void confirmPasswordReset(@Valid @RequestBody PasswordResetConfirm request) {
        passwordResetService.confirm(request.token(), request.newPassword());
    }

    @GetMapping("/me")
    public UserResponse me(@RequestHeader(SecurityHeaders.USER_ID) UUID userId) {
        return userService.get(userId);
    }

    @PatchMapping("/me")
    public UserResponse updateMe(@RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                 @Valid @RequestBody UpdateProfileRequest request) {
        return userService.updateProfile(userId, request);
    }

    @DeleteMapping("/users/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteUser(@RequestHeader(SecurityHeaders.USER_ROLE) Role role,
                           @RequestHeader(SecurityHeaders.USER_ID) UUID actorId,
                           @PathVariable UUID id) {
        requireAdmin(role);
        userService.delete(id, actorId);
    }

    @GetMapping("/users")
    public List<UserResponse> users(@RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        requireAdmin(role);
        return userService.list();
    }

    @GetMapping("/internal/users/{id}")
    public UserResponse internalUser(@PathVariable UUID id) {
        return userService.get(id);
    }

    @PatchMapping("/users/{id}/role")
    public UserResponse updateRole(@RequestHeader(SecurityHeaders.USER_ROLE) Role role,
                                   @PathVariable UUID id,
                                   @Valid @RequestBody UpdateRoleRequest request) {
        requireAdmin(role);
        return userService.updateRole(id, request.role());
    }

    @PatchMapping("/users/{id}/active")
    public UserResponse updateActive(@RequestHeader(SecurityHeaders.USER_ROLE) Role role,
                                     @PathVariable UUID id,
                                     @Valid @RequestBody UpdateActiveRequest request) {
        requireAdmin(role);
        return userService.updateActive(id, request.active());
    }

    @GetMapping("/stats")
    public Map<String, Object> stats(@RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        requireAdmin(role);
        return userService.stats();
    }

    private void requireAdmin(Role role) {
        if (role != Role.ADMIN) {
            throw new com.smartdesk.auth.error.ApiException(HttpStatus.FORBIDDEN,
                    "Action réservée aux administrateurs");
        }
    }
}
