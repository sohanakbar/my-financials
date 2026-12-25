package com.google.android.datatransport.runtime;

import android.content.Context;
import com.google.android.datatransport.*;

/** Takes the place of Google's usage-reporting module, which is not in this app. Everything handed to it is dropped. */
public final class TransportRuntime {
    private static final TransportRuntime ONE = new TransportRuntime();
    public static void initialize(Context c) { }
    public static TransportRuntime getInstance() { return ONE; }
    public TransportFactory newFactory(Destination d) {
        return new TransportFactory() {
            @Override public <T> Transport<T> getTransport(String n, Class<T> c, Transformer<T, byte[]> f) { return new Nothing<>(); }
            @Override public <T> Transport<T> getTransport(String n, Class<T> c, Encoding e, Transformer<T, byte[]> f) { return new Nothing<>(); }
        };
    }
    private static final class Nothing<T> implements Transport<T> {
        @Override public void send(Event<T> e) { }
        @Override public void schedule(Event<T> e, TransportScheduleCallback c) { c.onSchedule(null); }
    }
}
