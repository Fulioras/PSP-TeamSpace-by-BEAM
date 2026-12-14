import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useState } from "react";
import { FlatList, RefreshControl, Text, View } from "react-native";
import type { Task, TaskStatus } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import { Button, Caption, Card, ErrorText, Hint, Row, Screen, Segmented, StatusBadge } from "../../components/ui";
import { useTasks } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import { formatShortDate, STATUS_LABELS, todayIn } from "../../lib/format";
import type { RootStackParamList } from "../../navigation/types";

const COLUMNS: TaskStatus[] = ["OPEN", "IN_PROGRESS", "PENDING_REVIEW", "DONE"];
type Filter = "all" | "mine";

/** The team task board (spec 2.4): one column per status, shown as tabs on a phone; updates live. */
export default function TasksTab({ teamId }: { teamId: number }) {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const me = useMe();
  const { isManager } = useTeamAccess(teamId);
  const tasks = useTasks(teamId);
  const [status, setStatus] = useState<TaskStatus>("OPEN");
  const [filter, setFilter] = useState<Filter>("all");
  const today = todayIn(me);

  const visible = (tasks.data ?? []).filter((t) => filter === "all" || t.assignee?.id === me.id);
  const count = (s: TaskStatus) => visible.filter((t) => t.status === s).length;
  const shown = visible
    .filter((t) => t.status === status)
    .sort((a, b) => (a.dueDate ?? "9999").localeCompare(b.dueDate ?? "9999") || (b.updatedAt ?? "").localeCompare(a.updatedAt ?? ""));

  const renderTask = ({ item }: { item: Task }) => {
    const overdue = !!item.dueDate && item.dueDate < today && item.status !== "DONE";
    return (
      <Card onPress={() => navigation.navigate("Task", { teamId, taskId: item.id! })}>
        <Text style={{ fontSize: 16, fontWeight: "600", marginBottom: 4 }}>{item.title}</Text>
        <Row style={{ justifyContent: "space-between" }}>
          <Caption>{item.assignee ? `${item.assignee.displayName}` : "Unassigned"}</Caption>
          {item.dueDate ? (
            <Caption style={overdue ? { color: "#dc2626", fontWeight: "700" } : undefined}>Due {formatShortDate(item.dueDate, me)}</Caption>
          ) : null}
        </Row>
        {item.reviewComment && item.status === "IN_PROGRESS" ? <Caption style={{ marginTop: 4 }}>Returned: {item.reviewComment}</Caption> : null}
      </Card>
    );
  };

  return (
    <Screen style={{ paddingBottom: 0 }}>
      <Segmented
        options={[
          { value: "all", label: "All tasks" },
          { value: "mine", label: "Assigned to me" },
        ]}
        value={filter}
        onChange={setFilter}
      />
      <Segmented options={COLUMNS.map((s) => ({ value: s, label: `${STATUS_LABELS[s].replace("Pending review", "Review")} ${count(s)}` }))} value={status} onChange={setStatus} />
      <View style={{ marginBottom: 6 }}>
        <StatusBadge status={status} />
      </View>
      <FlatList
        data={shown}
        keyExtractor={(task) => String(task.id)}
        renderItem={renderTask}
        refreshControl={<RefreshControl refreshing={tasks.isRefetching} onRefresh={() => void tasks.refetch()} />}
        ListEmptyComponent={tasks.isLoading ? <Hint /> : <Hint>No tasks here.</Hint>}
      />
      <ErrorText error={tasks.error} />
      {isManager && <Button title="New task" style={{ marginVertical: 10 }} onPress={() => navigation.navigate("TaskForm", { teamId })} />}
    </Screen>
  );
}
