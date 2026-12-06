/** Shared building blocks for the redesigned mobile screens: glass cards,
 *  gradient buttons, the animated Lotus reactor, the protection ring and the
 *  7-day bar chart. Colours come from the palette only. */
import React, { useEffect, useRef } from "react";
import { Animated, Easing, Pressable, StyleProp, StyleSheet, Text, TextStyle, View, ViewStyle } from "react-native";
import { LinearGradient } from "expo-linear-gradient";
import { Palette } from "./theme";

export function Card({ C, children, style }: { C: Palette; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[{ backgroundColor: C.surface, borderColor: C.border, borderWidth: 1, borderRadius: 18, padding: 16, marginBottom: 12 }, style]}>
      {children}
    </View>
  );
}

export function CardTitle({ C, title, right }: { C: Palette; title: string; right?: React.ReactNode }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
      <Text style={{ color: C.text, fontSize: 15, fontWeight: "700" }}>{title}</Text>
      {right}
    </View>
  );
}

export function Sub({ C, children, style }: { C: Palette; children: React.ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[{ color: C.muted, fontSize: 12.5, lineHeight: 18, marginBottom: 10 }, style]}>{children}</Text>;
}

export function GradButton({ C, label, onPress, disabled, style }: {
  C: Palette; label: string; onPress: () => void; disabled?: boolean; style?: StyleProp<ViewStyle>;
}) {
  return (
    <Pressable onPress={onPress} disabled={disabled} style={({ pressed }) => [{ marginBottom: 10, opacity: disabled ? 0.45 : pressed ? 0.85 : 1 }, style]}
      accessibilityRole="button" accessibilityLabel={label}>
      <LinearGradient colors={[C.accentFrom, C.accentTo]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
        style={{ borderRadius: 12, paddingVertical: 13, paddingHorizontal: 16, alignItems: "center" }}>
        <Text style={{ color: C.onAccent, fontWeight: "700", fontSize: 14 }}>{label}</Text>
      </LinearGradient>
    </Pressable>
  );
}

export function GhostButton({ C, label, onPress, disabled, danger, style }: {
  C: Palette; label: string; onPress: () => void; disabled?: boolean; danger?: boolean; style?: StyleProp<ViewStyle>;
}) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={label}
      style={({ pressed }) => [{
        borderWidth: 1, borderColor: danger ? C.dangerBorder : C.borderStrong, backgroundColor: pressed ? C.surfaceHi : "transparent",
        borderRadius: 12, paddingVertical: 11, paddingHorizontal: 14, alignItems: "center", marginBottom: 10, opacity: disabled ? 0.45 : 1,
      }, style]}>
      <Text style={{ color: danger ? C.danger : C.textSoft, fontWeight: "600", fontSize: 13 }}>{label}</Text>
    </Pressable>
  );
}

export function Pill({ C, text, tone = "accent" }: { C: Palette; text: string; tone?: "accent" | "success" | "warning" | "danger" | "muted" }) {
  const color = tone === "accent" ? C.glow : tone === "muted" ? C.muted : C[tone];
  return (
    <View style={{ borderRadius: 999, paddingHorizontal: 9, paddingVertical: 3, backgroundColor: tone === "accent" ? C.accentSoft : C.surfaceHi }}>
      <Text style={{ color, fontSize: 11, fontWeight: "700" }}>{text}</Text>
    </View>
  );
}

export function Row({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ flexDirection: "row", flexWrap: "wrap", gap: 8 }, style]}>{children}</View>;
}

/** Lotus's reactor: a glowing core inside counter-rotating partial rings.
 *  Tapping it fires a short pulse (same as the desktop reactor); every tap
 *  restarts it, so rapid taps always respond. */
export function Reactor({ C, size = 120, label }: { C: Palette; size?: number; label?: string }) {
  const spin = useRef(new Animated.Value(0)).current;
  const pulse = useRef(new Animated.Value(0)).current;
  const tap = useRef(new Animated.Value(0)).current;
  const onTap = () => {
    tap.stopAnimation();
    tap.setValue(0);
    Animated.timing(tap, { toValue: 1, duration: 380, easing: Easing.linear, useNativeDriver: true }).start();
  };
  useEffect(() => {
    const a = Animated.loop(Animated.timing(spin, { toValue: 1, duration: 9000, easing: Easing.linear, useNativeDriver: true }));
    const b = Animated.loop(Animated.sequence([
      Animated.timing(pulse, { toValue: 1, duration: 1600, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
      Animated.timing(pulse, { toValue: 0, duration: 1600, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
    ]));
    a.start();
    b.start();
    return () => { a.stop(); b.stop(); };
  }, [spin, pulse]);
  const cw = spin.interpolate({ inputRange: [0, 1], outputRange: ["0deg", "360deg"] });
  const ccw = spin.interpolate({ inputRange: [0, 1], outputRange: ["360deg", "0deg"] });
  // Tap pulse: a quick overshoot that settles back (desktop: click_bump), plus a white flash.
  const bump = tap.interpolate({ inputRange: [0, 0.3, 0.6, 1], outputRange: [0, 0.2, 0.08, 0] });
  const flash = tap.interpolate({ inputRange: [0, 0.2, 1], outputRange: [0, 0.6, 0] });
  const scale = Animated.add(pulse.interpolate({ inputRange: [0, 1], outputRange: [0.92, 1.06] }), bump);
  const ring = (d: number, w: number, color: string, rot: Animated.AnimatedInterpolation<string>, sides: Partial<ViewStyle>) => (
    <Animated.View style={{ position: "absolute", width: d, height: d, borderRadius: d / 2, borderWidth: w, borderColor: "transparent",
      ...sides, transform: [{ rotate: rot }] } as any} />
  );
  const core = size * 0.34;
  return (
    <Pressable onPress={onTap} style={{ width: size, height: size, alignItems: "center", justifyContent: "center" }}
      accessibilityLabel="Lotus reactor" accessibilityRole="button" accessibilityHint="Tap for a pulse">
      <View style={{ position: "absolute", width: size, height: size, borderRadius: size / 2, borderWidth: 1, borderColor: C.border }} />
      {ring(size * 0.92, 2, C.glow, cw, { borderTopColor: C.glow, borderRightColor: C.accentTo })}
      {ring(size * 0.72, 2, C.accentTo, ccw, { borderBottomColor: C.accentTo, borderLeftColor: C.glow })}
      {ring(size * 0.54, 1.5, C.glow, cw, { borderTopColor: C.accentFrom, borderBottomColor: C.glow })}
      <Animated.View style={{ width: core, height: core, borderRadius: core / 2, overflow: "hidden", transform: [{ scale }],
        shadowColor: C.glow, shadowOpacity: 0.9, shadowRadius: 16, shadowOffset: { width: 0, height: 0 } }}>
        <LinearGradient colors={[C.glow, C.accentTo, C.accentFrom]} style={{ flex: 1, alignItems: "center", justifyContent: "center" }}>
          {label ? <Text style={{ color: C.onAccent, fontWeight: "800", fontSize: core * 0.3 }}>{label}</Text> : null}
        </LinearGradient>
        <Animated.View pointerEvents="none" style={{ position: "absolute", top: 0, left: 0, right: 0, bottom: 0, backgroundColor: "#ffffff", opacity: flash }} />
      </Animated.View>
    </Pressable>
  );
}

/** Protection ring: one node per check around a circle, lit when it passes. */
export function NodeRing({ C, total, lit, size = 150 }: { C: Palette; total: number; lit: number; size?: number }) {
  const r = size / 2 - 10;
  const nodes = Array.from({ length: total }, (_, i) => {
    const a = (i / total) * Math.PI * 2 - Math.PI / 2;
    return { x: size / 2 + r * Math.cos(a) - 7, y: size / 2 + r * Math.sin(a) - 7, on: i < lit };
  });
  return (
    <View style={{ width: size, height: size }} accessibilityLabel={`${lit} of ${total} protections on`}>
      <View style={{ position: "absolute", left: 10, top: 10, width: size - 20, height: size - 20, borderRadius: size, borderWidth: 2, borderColor: C.border }} />
      {nodes.map((n, i) => (
        <View key={i} style={{ position: "absolute", left: n.x, top: n.y, width: 14, height: 14, borderRadius: 7,
          backgroundColor: n.on ? C.glow : C.surfaceHi, borderWidth: 2, borderColor: n.on ? C.accentTo : C.borderStrong,
          shadowColor: C.glow, shadowOpacity: n.on ? 0.9 : 0, shadowRadius: 6, shadowOffset: { width: 0, height: 0 } }} />
      ))}
      <View style={[StyleSheet.absoluteFill, { alignItems: "center", justifyContent: "center" }]}>
        <Text style={{ color: C.text, fontSize: 34, fontWeight: "800" }}>{lit}<Text style={{ color: C.muted, fontSize: 18 }}>/{total}</Text></Text>
        <Text style={{ color: C.muted, fontSize: 11, marginTop: 2 }}>protections on</Text>
      </View>
    </View>
  );
}

/** Simple 7-day bars. Empty data shows an honest empty state. */
export function Bars({ C, data, height = 110 }: { C: Palette; data: { label: string; files: number }[]; height?: number }) {
  const max = Math.max(0, ...data.map((d) => d.files));
  if (!max) return <Text style={{ color: C.muted, fontSize: 12.5, paddingVertical: 18 }}>No scans in the last 7 days.</Text>;
  return (
    <View style={{ flexDirection: "row", alignItems: "flex-end", height: height + 22, gap: 8 }}>
      {data.map((d, i) => (
        <View key={i} style={{ flex: 1, alignItems: "center" }}>
          <Text style={{ color: C.muted, fontSize: 9, marginBottom: 3 }}>{d.files || ""}</Text>
          <View style={{ width: "100%", height: Math.max(3, (d.files / max) * height), borderRadius: 6, overflow: "hidden", backgroundColor: C.surfaceHi }}>
            {d.files ? <LinearGradient colors={[C.glow, C.accentFrom]} style={{ flex: 1 }} /> : null}
          </View>
          <Text style={{ color: C.dim, fontSize: 10, marginTop: 4 }}>{d.label}</Text>
        </View>
      ))}
    </View>
  );
}

export function Stat({ C, value, label }: { C: Palette; value: string; label: string }) {
  return (
    <View style={{ flexBasis: "47%", flexGrow: 1, backgroundColor: C.surface, borderColor: C.border, borderWidth: 1, borderRadius: 16, padding: 14 }}>
      <Text style={{ color: C.text, fontSize: 24, fontWeight: "800" }}>{value}</Text>
      <Text style={{ color: C.muted, fontSize: 12, marginTop: 2 }}>{label}</Text>
    </View>
  );
}

export function ListRow({ C, title, detail, onPress, right }: {
  C: Palette; title: string; detail?: string; onPress?: () => void; right?: React.ReactNode;
}) {
  return (
    <Pressable onPress={onPress} disabled={!onPress} accessibilityRole={onPress ? "button" : undefined}
      style={({ pressed }) => ({ flexDirection: "row", alignItems: "center", paddingVertical: 13, borderBottomWidth: 1, borderBottomColor: C.border,
        opacity: pressed ? 0.7 : 1 })}>
      <View style={{ flex: 1 }}>
        <Text style={{ color: C.text, fontSize: 14, fontWeight: "600" }}>{title}</Text>
        {detail ? <Text style={{ color: C.muted, fontSize: 12, marginTop: 2 }}>{detail}</Text> : null}
      </View>
      {right ?? (onPress ? <Text style={{ color: C.dim, fontSize: 18 }}>›</Text> : null)}
    </Pressable>
  );
}
