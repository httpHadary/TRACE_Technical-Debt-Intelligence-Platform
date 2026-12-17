package com.trace.auth.infrastructure.security;

import org.junit.jupiter.api.Test;

import java.util.Base64;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TokenCipherTest {

    private static final String KEY = Base64.getEncoder().encodeToString(new byte[32]);

    @Test
    void roundTripsAndNeverStoresPlaintext() {
        TokenCipher cipher = new TokenCipher(KEY);
        byte[] stored = cipher.encrypt("gho_secret");

        assertThat(new String(stored)).doesNotContain("gho_secret");
        assertThat(cipher.decrypt(stored)).isEqualTo("gho_secret");
    }

    @Test
    void usesAFreshIvEachTime() {
        TokenCipher cipher = new TokenCipher(KEY);
        assertThat(cipher.encrypt("same")).isNotEqualTo(cipher.encrypt("same"));
    }

    @Test
    void rejectsKeysOfTheWrongLength() {
        assertThatThrownBy(() -> new TokenCipher(Base64.getEncoder().encodeToString(new byte[16])))
                .isInstanceOf(IllegalStateException.class);
    }
}
