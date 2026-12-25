package bd.myfinancials;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.zip.GZIPOutputStream;
import javax.crypto.*;
import javax.crypto.spec.*;

/** Encrypts the history so only a laptop that knows the code can read it. File: "MFP1", salt 16, nonce 12, AES-256-GCM text with its tag. */
final class Pack {
    static byte[] seal(String json, String code) throws Exception {
        ByteArrayOutputStream z = new ByteArrayOutputStream();
        try (GZIPOutputStream g = new GZIPOutputStream(z)) { g.write(json.getBytes(StandardCharsets.UTF_8)); }
        byte[] salt = new byte[16], nonce = new byte[12];
        SecureRandom r = new SecureRandom();
        r.nextBytes(salt);
        r.nextBytes(nonce);
        byte[] key = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(new PBEKeySpec(code.toCharArray(), salt, 200_000, 256)).getEncoded();
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
        c.updateAAD("my-financials-phone".getBytes(StandardCharsets.UTF_8));
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.write("MFP1".getBytes(StandardCharsets.UTF_8));
        o.write(salt);
        o.write(nonce);
        o.write(c.doFinal(z.toByteArray()));
        return o.toByteArray();
    }
}
