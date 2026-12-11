import type { ReactNode } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type TextStyle,
  type ViewStyle,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { errorMessage, type TaskStatus } from "../api/client";
import { initials, STATUS_LABELS } from "../lib/format";

export const colors = {
  bg: "#f6f7f9",
  surface: "#ffffff",
  text: "#111827",
  muted: "#6b7280",
  line: "#e5e7eb",
  lineStrong: "#d1d5db",
  accent: "#2563eb",
  accentSoft: "#dbeafe",
  danger: "#dc2626",
  dangerSoft: "#fee2e2",
  success: "#16a34a",
  warning: "#d97706",
  mention: "#fef3c7",
  mentionMe: "#fde68a",
  highlight: "#fef9c3",
};

export const STATUS_COLORS: Record<TaskStatus, string> = {
  OPEN: "#6b7280",
  IN_PROGRESS: "#2563eb",
  PENDING_REVIEW: "#d97706",
  DONE: "#16a34a",
};

export function Screen({ children, scroll = false, style }: { children: ReactNode; scroll?: boolean; style?: StyleProp<ViewStyle> }) {
  const body = scroll ? (
    <ScrollView contentContainerStyle={[styles.screenBody, style]} keyboardShouldPersistTaps="handled">
      {children}
    </ScrollView>
  ) : (
    <View style={[styles.screenBody, { flex: 1 }, style]}>{children}</View>
  );
  return (
    <SafeAreaView style={styles.screen} edges={["bottom", "left", "right"]}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        {body}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

export function Title({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[styles.title, style]}>{children}</Text>;
}

export function Caption({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[styles.caption, style]}>{children}</Text>;
}

export function Hint({ children }: { children?: ReactNode }) {
  if (children === undefined) return <ActivityIndicator style={{ margin: 16 }} color={colors.muted} />;
  return <Text style={styles.hint}>{children}</Text>;
}

type ButtonProps = {
  title: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  disabled?: boolean;
  loading?: boolean;
  small?: boolean;
  style?: StyleProp<ViewStyle>;
};

export function Button({ title, onPress, variant = "primary", disabled, loading, small, style }: ButtonProps) {
  const off = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off }}
      onPress={onPress}
      disabled={off}
      style={({ pressed }) => [styles.button, small && styles.buttonSmall, buttonVariants[variant], off && { opacity: 0.5 }, pressed && { opacity: 0.8 }, style]}
    >
      {loading ? (
        <ActivityIndicator color={variant === "primary" || variant === "danger" ? "#fff" : colors.accent} />
      ) : (
        <Text style={[styles.buttonText, small && { fontSize: 14 }, { color: variant === "primary" || variant === "danger" ? "#fff" : variant === "ghost" ? colors.accent : colors.text }]}>{title}</Text>
      )}
    </Pressable>
  );
}

const buttonVariants: Record<NonNullable<ButtonProps["variant"]>, ViewStyle> = {
  primary: { backgroundColor: colors.accent },
  secondary: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.lineStrong },
  ghost: { backgroundColor: "transparent" },
  danger: { backgroundColor: colors.danger },
};

export function Field({ label, hint, ...props }: TextInputProps & { label: string; hint?: string }) {
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput placeholderTextColor={colors.muted} {...props} style={[styles.input, props.multiline && { minHeight: 90, textAlignVertical: "top" }, props.style]} />
      {hint ? <Text style={styles.caption}>{hint}</Text> : null}
    </View>
  );
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return <Text style={styles.error}>{typeof error === "string" ? error : errorMessage(error)}</Text>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <Text style={styles.notice}>{children}</Text>;
}

export function Card({ children, style, onPress }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void }) {
  if (onPress) {
    return (
      <Pressable onPress={onPress} style={({ pressed }) => [styles.card, pressed && { backgroundColor: colors.bg }, style]}>
        {children}
      </Pressable>
    );
  }
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Badge({ count, max = 99 }: { count: number; max?: number }) {
  if (count <= 0) return null;
  return (
    <View style={styles.badge}>
      <Text style={styles.badgeText}>{count > max ? `${max}+` : count}</Text>
    </View>
  );
}

export function Avatar({ name, size = 36, online }: { name: string; size?: number; online?: boolean }) {
  return (
    <View style={{ width: size, height: size }}>
      <View style={[styles.avatar, { width: size, height: size, borderRadius: size / 2 }]}>
        <Text style={{ color: colors.accent, fontWeight: "700", fontSize: size * 0.38 }}>{initials(name)}</Text>
      </View>
      {online !== undefined && (
        <View style={[styles.presence, { backgroundColor: online ? colors.success : colors.lineStrong }]} />
      )}
    </View>
  );
}

export function StatusBadge({ status }: { status: TaskStatus }) {
  return (
    <View style={[styles.pill, { backgroundColor: `${STATUS_COLORS[status]}22` }]}>
      <Text style={{ color: STATUS_COLORS[status], fontSize: 12, fontWeight: "600" }}>{STATUS_LABELS[status]}</Text>
    </View>
  );
}

export function Segmented<T extends string>({ options, value, onChange }: { options: { value: T; label: string }[]; value: T; onChange: (value: T) => void }) {
  return (
    <View style={styles.segmented}>
      {options.map((option) => (
        <Pressable key={option.value} onPress={() => onChange(option.value)} style={[styles.segment, value === option.value && styles.segmentOn]}>
          <Text numberOfLines={1} style={{ fontSize: 13, fontWeight: value === option.value ? "700" : "500", color: value === option.value ? colors.text : colors.muted }}>
            {option.label}
          </Text>
        </Pressable>
      ))}
    </View>
  );
}

/** Bottom sheet used for forms and action menus. */
export function Sheet({ visible, title, onClose, children }: { visible: boolean; title?: string; onClose: () => void; children: ReactNode }) {
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <Pressable style={styles.backdrop} onPress={onClose} accessibilityLabel="Close" />
        <SafeAreaView edges={["bottom"]} style={styles.sheet}>
          <View style={styles.grabber} />
          {title ? <Text style={[styles.title, { fontSize: 18, marginBottom: 12 }]}>{title}</Text> : null}
          <ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: 520 }}>
            {children}
          </ScrollView>
        </SafeAreaView>
      </KeyboardAvoidingView>
    </Modal>
  );
}

export function SheetAction({ label, onPress, danger }: { label: string; onPress: () => void; danger?: boolean }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.sheetAction, pressed && { backgroundColor: colors.bg }]}>
      <Text style={{ fontSize: 16, color: danger ? colors.danger : colors.text }}>{label}</Text>
    </Pressable>
  );
}

export function Row({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ flexDirection: "row", alignItems: "center", gap: 8 }, style]}>{children}</View>;
}

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  screenBody: { padding: 16 },
  title: { fontSize: 22, fontWeight: "700", color: colors.text, marginBottom: 8 },
  caption: { fontSize: 12, color: colors.muted },
  hint: { color: colors.muted, textAlign: "center", margin: 16 },
  label: { fontSize: 14, fontWeight: "600", color: colors.text, marginBottom: 4 },
  input: {
    borderWidth: 1,
    borderColor: colors.lineStrong,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 16,
    backgroundColor: colors.surface,
    color: colors.text,
  },
  button: { borderRadius: 8, paddingVertical: 12, paddingHorizontal: 16, alignItems: "center", justifyContent: "center", minHeight: 46 },
  buttonSmall: { paddingVertical: 6, paddingHorizontal: 10, minHeight: 34 },
  buttonText: { fontSize: 16, fontWeight: "600" },
  error: { color: colors.danger, marginTop: 6 },
  notice: { backgroundColor: colors.accentSoft, color: colors.text, padding: 12, borderRadius: 8, marginBottom: 12 },
  card: { backgroundColor: colors.surface, borderRadius: 10, borderWidth: 1, borderColor: colors.line, padding: 12, marginBottom: 8 },
  badge: { backgroundColor: colors.danger, borderRadius: 10, minWidth: 20, height: 20, paddingHorizontal: 6, alignItems: "center", justifyContent: "center" },
  badgeText: { color: "#fff", fontSize: 12, fontWeight: "700" },
  avatar: { backgroundColor: colors.accentSoft, alignItems: "center", justifyContent: "center" },
  presence: { position: "absolute", right: -1, bottom: -1, width: 12, height: 12, borderRadius: 6, borderWidth: 2, borderColor: colors.surface },
  pill: { borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, alignSelf: "flex-start" },
  segmented: { flexDirection: "row", backgroundColor: colors.line, borderRadius: 8, padding: 2, marginBottom: 12 },
  segment: { flex: 1, alignItems: "center", paddingVertical: 7, borderRadius: 6 },
  segmentOn: { backgroundColor: colors.surface },
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.35)" },
  sheet: { backgroundColor: colors.surface, borderTopLeftRadius: 16, borderTopRightRadius: 16, padding: 16, paddingTop: 8 },
  grabber: { alignSelf: "center", width: 40, height: 4, borderRadius: 2, backgroundColor: colors.lineStrong, marginBottom: 12 },
  sheetAction: { paddingVertical: 14, paddingHorizontal: 4, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
});
