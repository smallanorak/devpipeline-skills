package com.example.common.config;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * 生产启动守卫：非 dev/test 档强制校验敏感配置，不合格直接拒绝启动。
 * 配套：开发默认值只写在 application-dev.yml；主配置写 ${ENV:}。
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class StartupGuard implements ApplicationRunner {

    private static final String DEV_SECRET_PREFIX = "dev-only-secret";

    private final Environment environment;

    @Value("${app.jwt.secret:}")
    private String jwtSecret;

    @Value("${app.storage.secret:}")
    private String storageSecret;

    @Value("${spring.datasource.password:}")
    private String dbPassword;

    @Override
    public void run(ApplicationArguments args) {
        if (environment.acceptsProfiles(Profiles.of("dev", "test"))) {
            log.warn("StartupGuard skipped: dev/test profile");
            return;
        }
        List<String> errors = new ArrayList<>();
        if (!StringUtils.hasText(jwtSecret) || jwtSecret.getBytes(StandardCharsets.UTF_8).length < 32
                || jwtSecret.startsWith(DEV_SECRET_PREFIX)) {
            errors.add("app.jwt.secret 未注入、短于 32 字节或仍是开发占位值（请设置环境变量 JWT_SECRET）");
        }
        if (!StringUtils.hasText(storageSecret) || storageSecret.length() < 16) {
            errors.add("app.storage.secret 未注入或过短（请设置环境变量 STORAGE_SECRET）");
        }
        if (!StringUtils.hasText(dbPassword)) {
            errors.add("spring.datasource.password 为空（请设置环境变量 DB_PASSWORD）");
        }
        if (!errors.isEmpty()) {
            throw new IllegalStateException("生产配置校验未通过，拒绝启动：\n - " + String.join("\n - ", errors));
        }
        log.info("StartupGuard passed");
    }
}