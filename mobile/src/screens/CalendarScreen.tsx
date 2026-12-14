import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { api, unwrap, type Task } from "../api/client";
import { useMe } from "../auth/AuthProvider";
import { Button, Caption, Card, colors, ErrorText, Hint, Row, Screen, StatusBadge, STATUS_COLORS } from "../components/ui";
import { keys, useTeams } from "../hooks/queries";
import { formatDay, formatMonth, isoDate, todayIn } from "../lib/format";
import type { ScreenProps } from "../navigation/types";

const WEEKDAYS = ["M", "T", "W", "T", "F", "S", "S"];

/** Personal calendar (spec 1.2 Could have): only the user's own tasks by due date, from all teams. */
export default function CalendarScreen({ navigation }: ScreenProps<"Calendar">) {
  const me = useMe();
  const today = todayIn(me);
  const [month, setMonth] = useState(() => {
    const [year, monthNumber] = today.split("-").map(Number);
    return new Date(year, monthNumber - 1, 1);
  });
  const [selected, setSelected] = useState(today);
  const first = isoDate(month);
  const last = isoDate(new Date(month.getFullYear(), month.getMonth() + 1, 0));
  const { data: teams = [] } = useTeams();
  const { data: tasks = [], isLoading, error } = useQuery({
    queryKey: keys.calendar(first, last),
    queryFn: () => unwrap(api.GET("/users/me/tasks", { params: { query: { from: first, to: last } } })).then((r) => r.items ?? []),
  });
  const teamNames = new Map(teams.map((t) => [t.id, t.name]));
  const byDay = new Map<string, Task[]>();
  for (const task of tasks) {
    if (task.dueDate) byDay.set(task.dueDate, [...(byDay.get(task.dueDate) ?? []), task]);
  }
  const leading = (month.getDay() + 6) % 7;
  const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(leading).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);
  const shift = (delta: number) => setMonth(new Date(month.getFullYear(), month.getMonth() + delta, 1));
  const dayKey = (day: number) => isoDate(new Date(month.getFullYear(), month.getMonth(), day));
  const selectedTasks = byDay.get(selected) ?? [];

  return (
    <Screen style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={{ padding: 16 }}>
        <Row style={{ justifyContent: "space-between", marginBottom: 8 }}>
          <Button title="‹" variant="secondary" small onPress={() => shift(-1)} />
          <Text style={{ fontSize: 18, fontWeight: "700" }}>{formatMonth(month, me)}</Text>
          <Button title="›" variant="secondary" small onPress={() => shift(1)} />
        </Row>
        <View style={styles.grid}>
          {WEEKDAYS.map((day, index) => (
            <Text key={index} style={styles.weekday}>
              {day}
            </Text>
          ))}
          {cells.map((day, index) => {
            if (day === null) return <View key={index} style={styles.cell} />;
            const key = dayKey(day);
            const due = byDay.get(key) ?? [];
            return (
              <Pressable key={index} style={[styles.cell, key === selected && styles.selected]} onPress={() => setSelected(key)}>
                <Text style={[styles.dayNumber, key === today && styles.today]}>{day}</Text>
                <View style={styles.dots}>
                  {due.slice(0, 3).map((task) => (
                    <View key={task.id} style={[styles.dot, { backgroundColor: STATUS_COLORS[task.status ?? "OPEN"] }]} />
                  ))}
                </View>
              </Pressable>
            );
          })}
        </View>
        {isLoading && <Hint />}
        <ErrorText error={error} />
        <Text style={{ fontSize: 16, fontWeight: "700", marginTop: 16, marginBottom: 8 }}>{formatDay(selected, me)}</Text>
        {selectedTasks.length === 0 && <Caption>No tasks due on this day.</Caption>}
        {selectedTasks.map((task) => (
          <Card key={task.id} onPress={() => navigation.navigate("Task", { teamId: task.teamId!, taskId: task.id! })}>
            <Text style={{ fontWeight: "600" }}>{task.title}</Text>
            <Row style={{ justifyContent: "space-between", marginTop: 4 }}>
              <Caption>{teamNames.get(task.teamId) ?? "Team"}</Caption>
              <StatusBadge status={task.status ?? "OPEN"} />
            </Row>
          </Card>
        ))}
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", backgroundColor: colors.surface, borderRadius: 10, borderWidth: 1, borderColor: colors.line, padding: 4 },
  weekday: { width: `${100 / 7}%`, textAlign: "center", color: colors.muted, fontSize: 12, paddingVertical: 4 },
  cell: { width: `${100 / 7}%`, aspectRatio: 1, alignItems: "center", justifyContent: "center", borderRadius: 8 },
  selected: { backgroundColor: colors.accentSoft },
  dayNumber: { fontSize: 15, color: colors.text },
  today: { color: colors.accent, fontWeight: "800" },
  dots: { flexDirection: "row", gap: 2, height: 6, marginTop: 2 },
  dot: { width: 5, height: 5, borderRadius: 3 },
});
