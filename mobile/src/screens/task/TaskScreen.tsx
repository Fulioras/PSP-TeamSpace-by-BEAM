import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLayoutEffect, useState } from "react";
import { Alert, Text, View } from "react-native";
import { ApiError, api, unwrap, type Task, type TaskStatus } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import { Button, Caption, Card, ErrorText, Field, Hint, Notice, Row, Screen, Sheet, SheetAction, StatusBadge } from "../../components/ui";
import { keys, useMembers, useTasks } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import { formatDate, formatDateTime } from "../../lib/format";
import type { ScreenProps } from "../../navigation/types";

/** Task details and the status workflow of spec 2.4; only the actions the user's role allows are shown. */
export default function TaskScreen({ navigation, route }: ScreenProps<"Task">) {
  const { teamId, taskId } = route.params;
  const me = useMe();
  const client = useQueryClient();
  const { team, isOwner, isManager } = useTeamAccess(teamId);
  const { data: tasks } = useTasks(teamId);
  const { data: members = [] } = useMembers(teamId);
  // The board may not hold the task yet (opened from a notification); load it on its own then.
  const single = useQuery({
    queryKey: ["task", taskId],
    enabled: !!tasks && !tasks.some((t) => t.id === taskId),
    queryFn: () => unwrap(api.GET("/tasks/{taskId}", { params: { path: { taskId } } })),
  });
  const task = tasks?.find((t) => t.id === taskId) ?? single.data;
  const [comment, setComment] = useState("");
  const [picking, setPicking] = useState(false);

  useLayoutEffect(() => {
    navigation.setOptions({ title: team?.name ? `Task · ${team.name}` : "Task" });
  }, [navigation, team?.name]);

  const mutation = useMutation({
    mutationFn: (run: () => Promise<Task | void>) => run(),
    onSuccess: (updated) => {
      if (updated) client.setQueryData<Task[]>(keys.tasks(teamId), (list) => list?.map((t) => (t.id === updated.id ? updated : t)));
      else client.invalidateQueries({ queryKey: keys.tasks(teamId) });
    },
    onError: (error) => {
      // Spec 2.4: someone else changed the task first; refresh the card.
      if (error instanceof ApiError && ["INVALID_STATUS_TRANSITION", "TASK_ALREADY_ASSIGNED"].includes(error.code)) {
        client.invalidateQueries({ queryKey: keys.tasks(teamId) });
      }
    },
  });

  if (!task) return <Screen>{single.isError ? <ErrorText error={single.error} /> : <Hint />}</Screen>;

  const canManage = isOwner || (team?.myRole === "ADMIN" && task.createdBy?.id === me.id);
  // Spec 2.4 Abandon: the assignee cannot unassign themselves; they ask an Owner or Admin.
  const canUnassign = canManage && task.assignee?.id !== me.id;
  const isAssignee = task.assignee?.id === me.id;
  const assignable = members.filter((m) => isOwner || m.role === "MEMBER");
  const done = task.status === "DONE";

  const status = (value: TaskStatus, reviewComment?: string) =>
    mutation.mutate(() => unwrap(api.POST("/tasks/{taskId}/status", { params: { path: { taskId } }, body: { status: value, comment: reviewComment } })));
  const assign = (assigneeId: number | null) =>
    mutation.mutate(() => unwrap(api.PATCH("/tasks/{taskId}/assignee", { params: { path: { taskId } }, body: { assigneeId } })));
  const take = () => mutation.mutate(() => unwrap(api.POST("/tasks/{taskId}/take", { params: { path: { taskId } } })));
  const remove = () =>
    Alert.alert("Delete task?", "This cannot be undone.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: () =>
          mutation.mutate(async () => {
            await unwrap(api.DELETE("/tasks/{taskId}", { params: { path: { taskId } } }));
            navigation.goBack();
          }),
      },
    ]);

  return (
    <Screen scroll>
      <Text style={{ fontSize: 20, fontWeight: "700", marginBottom: 8 }}>{task.title}</Text>
      <Card>
        <Detail label="Status">
          <StatusBadge status={task.status ?? "OPEN"} />
        </Detail>
        <Detail label="Assignee">
          <Text>{task.assignee ? `${task.assignee.displayName} (@${task.assignee.tag})` : "Unassigned"}</Text>
        </Detail>
        <Detail label="Due">
          <Text>{task.dueDate ? formatDate(task.dueDate, me) : "No due date"}</Text>
        </Detail>
        <Detail label="Created by">
          <Text>{task.createdBy?.displayName}</Text>
        </Detail>
        <Detail label="Updated">
          <Text>{formatDateTime(task.updatedAt!, me)}</Text>
        </Detail>
      </Card>
      {task.description ? (
        <Card>
          <Text>{task.description}</Text>
        </Card>
      ) : null}
      {task.reviewComment ? <Notice>Review comment: {task.reviewComment}</Notice> : null}

      <View style={{ gap: 8, marginTop: 8 }}>
        {task.status === "OPEN" && !task.assignee && <Button title="Take task" onPress={take} loading={mutation.isPending} />}
        {task.status === "OPEN" && task.assignee && (isAssignee || isManager) && <Button title="Start" onPress={() => status("IN_PROGRESS")} />}
        {task.status === "IN_PROGRESS" && (isAssignee || isManager) && <Button title="Submit for review" onPress={() => status("PENDING_REVIEW")} />}
        {task.status === "PENDING_REVIEW" && isManager && (
          <>
            <Button title="Approve" onPress={() => status("DONE")} />
            <Field label="Return with a comment" value={comment} onChangeText={setComment} maxLength={1000} placeholder="What needs to change?" multiline />
            <Button title="Return to In progress" variant="secondary" disabled={!comment.trim()} onPress={() => status("IN_PROGRESS", comment.trim())} />
          </>
        )}
        {canManage && !done && <Button title={task.assignee ? "Reassign" : "Assign"} variant="secondary" onPress={() => setPicking(true)} />}
        {canUnassign && !done && task.status !== "OPEN" && <Button title="Move to Open and unassign" variant="secondary" onPress={() => status("OPEN")} />}
        {canManage && !done && <Button title="Edit" variant="secondary" onPress={() => navigation.navigate("TaskForm", { teamId, taskId })} />}
        {canManage && <Button title="Delete" variant="danger" onPress={remove} />}
        {done && <Caption>Done tasks cannot change any more.</Caption>}
      </View>
      <ErrorText error={mutation.error} />

      <Sheet visible={picking} title="Assign to" onClose={() => setPicking(false)}>
        {canUnassign && task.assignee && (
          <SheetAction
            label="Unassigned"
            onPress={() => {
              setPicking(false);
              assign(null);
            }}
          />
        )}
        {assignable.map((m) => (
          <SheetAction
            key={m.id}
            label={`${m.id === task.assignee?.id ? "✓ " : ""}${m.displayName} (@${m.tag})`}
            onPress={() => {
              setPicking(false);
              assign(m.id!);
            }}
          />
        ))}
      </Sheet>
    </Screen>
  );
}

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <Row style={{ paddingVertical: 4 }}>
      <Text style={{ width: 96, color: "#6b7280" }}>{label}</Text>
      <View style={{ flex: 1 }}>{children}</View>
    </Row>
  );
}
