package de.sparkauslesen.agent;

import java.util.Map;

/** Minimaler JSON-Schreiber (keine Abhaengigkeiten). */
final class Json {
    private final StringBuilder sb = new StringBuilder(4096);
    private boolean first = true;

    private void sep() {
        if (!first) sb.append(',');
        first = false;
    }

    Json obj() { sep(); sb.append('{'); first = true; return this; }
    Json endObj() { sb.append('}'); first = false; return this; }
    Json arr() { sep(); sb.append('['); first = true; return this; }
    Json endArr() { sb.append(']'); first = false; return this; }

    Json key(String k) { sep(); quote(k); sb.append(':'); first = true; return this; }

    Json str(String s) {
        sep();
        quote(s);
        return this;
    }

    private void quote(String s) {
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                }
            }
        }
        sb.append('"');
    }

    Json num(double d) {
        sep();
        if (Double.isNaN(d) || Double.isInfinite(d)) sb.append("null");
        else if (d == Math.rint(d) && Math.abs(d) < 1e15) sb.append((long) d);
        else sb.append(String.format(java.util.Locale.ROOT, "%.3f", d));
        return this;
    }

    /** Fertiges JSON-Stueck als Wert einsetzen. */
    Json raw(String json) { sep(); sb.append(json); return this; }

    Json bool(boolean b) { sep(); sb.append(b); return this; }

    Json kv(String k, String v) { return key(k).str(v); }
    Json kv(String k, double v) { return key(k).num(v); }
    Json kv(String k, boolean v) { return key(k).bool(v); }

    Json numMap(String k, Map<String, ? extends Number> m) {
        key(k).obj();
        for (var e : m.entrySet()) kv(e.getKey(), e.getValue().doubleValue());
        return endObj();
    }

    @Override
    public String toString() { return sb.toString(); }
}
