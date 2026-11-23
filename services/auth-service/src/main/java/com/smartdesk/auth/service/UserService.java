package com.smartdesk.auth.service;

import com.smartdesk.auth.api.UpdateProfileRequest;
import com.smartdesk.auth.api.UserResponse;
import com.smartdesk.auth.domain.User;
import com.smartdesk.auth.domain.UserRepository;
import com.smartdesk.auth.error.ApiException;
import com.smartdesk.common.security.Role;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class UserService {

    private final UserRepository users;

    public UserService(UserRepository users) {
        this.users = users;
    }

    @Transactional(readOnly = true)
    public UserResponse get(UUID id) {
        return UserResponse.from(require(id));
    }

    @Transactional(readOnly = true)
    public List<UserResponse> list() {
        return users.findAllByOrderByCreatedAtDesc().stream().map(UserResponse::from).toList();
    }

    @Transactional
    public UserResponse updateRole(UUID id, Role role) {
        User user = require(id);
        user.setRole(role);
        return UserResponse.from(user);
    }

    @Transactional
    public UserResponse updateActive(UUID id, boolean active) {
        User user = require(id);
        user.setActive(active);
        return UserResponse.from(user);
    }

    @Transactional
    public UserResponse updateProfile(UUID id, UpdateProfileRequest request) {
        User user = require(id);
        user.setFullName(request.fullName().trim());
        user.setDepartment(request.department() == null ? null : request.department().trim());
        return UserResponse.from(user);
    }

    @Transactional
    public void delete(UUID id, UUID actorId) {
        if (id.equals(actorId)) {
            throw ApiException.forbidden("Vous ne pouvez pas supprimer votre propre compte");
        }
        User user = require(id);
        if (user.getRole() == Role.ADMIN && users.countByRole(Role.ADMIN) <= 1) {
            throw ApiException.forbidden("Impossible de supprimer le dernier administrateur");
        }
        users.delete(user);
    }

    @Transactional(readOnly = true)
    public Map<String, Object> stats() {
        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("totalUsers", users.count());
        stats.put("collaborators", users.countByRole(Role.COLLABORATOR));
        stats.put("agents", users.countByRole(Role.AGENT));
        stats.put("admins", users.countByRole(Role.ADMIN));
        return stats;
    }

    private User require(UUID id) {
        return users.findById(id).orElseThrow(() -> ApiException.notFound("Utilisateur introuvable"));
    }
}
