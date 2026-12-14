import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { api, unwrap } from "../../api/client";
import { Button, colors, ErrorText, Field, Hint, Screen } from "../../components/ui";
import { keys, useMembers, useTasks } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import type { ScreenProps } from "../../navigation/types";

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Create (Owner, Admin) or edit (Owner, Admin who created it) a task; spec 2.4 Fields. */
export default function TaskFormScreen({ navigation, route }: ScreenProps<"TaskForm">) {
  const { teamId, taskId } = route.params;
  const client = useQueryClient();
  const { isOwner } = useTeamAccess(teamId);
  const { data: tasks } = useTasks(teamId);
  const { data: members = [] } = useMembers(teamId);
  const task = taskId ? tasks?.find((t) => t.id === taskId) : undefined;
  const [title, setTitle] = useState(task?.title ?? "");
  const [description, setDescription] = useState(task?.description ?? "");
  const [dueDate, setDueDate] = useState(task?.dueDate ?? "");
  const [assigneeId, setAssigneeId] = useState<number | null>(null);
  // Spec 2.4 Assign: the Owner assigns to anyone, an Admin only to Members.
  const assignable = members.filter((m) => isOwner || m.role === "MEMBER");
  const validDate = !dueDate || DATE.test(dueDate);

  const save = useMutation({
    mutationFn: () =>
      task
        ? unwrap(api.PATCH("/tasks/{taskId}", { params: { path: { taskId: task.id! } }, body: { title: title.trim(), description, dueDate: dueDate || null } }))
        : unwrap(
            api.POST("/teams/{teamId}/tasks", {
              params: { path: { teamId } },
              body: { title: title.trim(), description, dueDate: dueDate || undefined, assigneeId: assigneeId ?? undefined },
            }),
          ),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: keys.tasks(teamId) });
      navigation.goBack();
    },
  });

  if (taskId && !task) return <Screen>{tasks ? <Hint>Task not found.</Hint> : <Hint />}</Screen>;

  return (
    <Screen scroll>
      <Field label="Title" value={title} onChangeText={setTitle} maxLength={120} autoFocus={!task} />
      <Field label="Description" value={description} onChangeText={setDescription} maxLength={2000} multiline />
      <Field
        label="Due date (optional)"
        value={dueDate}
        onChangeText={setDueDate}
        placeholder="YYYY-MM-DD"
        keyboardType="numbers-and-punctuation"
        maxLength={10}
        hint={validDate ? undefined : "Use the format YYYY-MM-DD, e.g. 2026-12-24"}
      />
      {!task && (
        <View style={{ marginBottom: 12 }}>
          <Text style={{ fontWeight: "600", marginBottom: 6 }}>Assignee (optional)</Text>
          {[{ id: null, label: "Unassigned" }, ...assignable.map((m) => ({ id: m.id!, label: `${m.displayName} (@${m.tag})` }))].map((option) => (
            <Pressable key={String(option.id)} onPress={() => setAssigneeId(option.id)} style={{ paddingVertical: 8 }}>
              <Text style={{ color: assigneeId === option.id ? colors.accent : colors.text, fontWeight: assigneeId === option.id ? "700" : "400" }}>
                {assigneeId === option.id ? "◉ " : "○ "}
                {option.label}
              </Text>
            </Pressable>
          ))}
        </View>
      )}
      <Button title="Save" onPress={() => save.mutate()} loading={save.isPending} disabled={!title.trim() || !validDate} />
      <ErrorText error={save.error} />
    </Screen>
  );
}
