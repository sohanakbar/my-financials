package com.google.android.datatransport.cct;

import com.google.android.datatransport.Encoding;
import com.google.android.datatransport.runtime.Destination;
import java.util.Set;

public final class CCTDestination implements Destination {
    public static final CCTDestination INSTANCE = new CCTDestination();
    public String getName() { return "nowhere"; }
    public byte[] getExtras() { return new byte[0]; }
    public Set<Encoding> getSupportedEncodings() { return Set.of(Encoding.of("proto"), Encoding.of("json")); }
}
