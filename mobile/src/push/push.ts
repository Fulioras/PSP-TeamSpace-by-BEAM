import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import * as SecureStore from "expo-secure-store";
import { useEffect } from "react";
import { Platform } from "react-native";
import { api, unwrap } from "../api/client";
import { onSignOut, useAuth } from "../auth/AuthProvider";
import { EAS_PROJECT_ID } from "../config";
import { notificationTarget } from "../lib/notifications";
import { navigationRef } from "../navigation/ref";

const DEVICE_KEY = "teamspace.deviceId";

// The server pushes only while the app has no open WebSocket (spec 2.13), so a push that arrives in the
// foreground is rare (e.g. just before reconnecting); show it anyway.
Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
});

/**
 * Asks for permission, gets the Expo push token (delivered by FCM on Android and APNs on iOS) and registers it
 * with POST /devices. Registering again is harmless: the server answers 200 for a known token.
 */
export async function registerForPush(): Promise<void> {
  if (!Device.isDevice || !EAS_PROJECT_ID) return;
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("default", { name: "TeamSpace", importance: Notifications.AndroidImportance.HIGH });
  }
  let { status } = await Notifications.getPermissionsAsync();
  if (status !== "granted") status = (await Notifications.requestPermissionsAsync()).status;
  if (status !== "granted") return;
  const { data: token } = await Notifications.getExpoPushTokenAsync({ projectId: EAS_PROJECT_ID });
  const device = await unwrap(api.POST("/devices", { body: { platform: Platform.OS === "ios" ? "IOS" : "ANDROID", token } }));
  if (device.id) await SecureStore.setItemAsync(DEVICE_KEY, String(device.id));
}

/** On logout the server deletes this device's push token (spec 2.1), so no pushes reach a signed-out phone. */
async function forgetDevice(): Promise<{ deviceId?: number }> {
  const stored = await SecureStore.getItemAsync(DEVICE_KEY);
  await SecureStore.deleteItemAsync(DEVICE_KEY);
  return stored ? { deviceId: Number(stored) } : {};
}

// The last tapped push stays available for the whole app run, so without this a logout and login (or a
// remount of the signed-in tree) would open the same message again.
const handled = new Set<string>();

type PushData = { teamId?: number; channelId?: number; messageId?: number; taskId?: number; notificationId?: number };

/** Tapping a push opens the channel around the message, or the task (spec 2.13), and marks it read. */
function openFromPush(response: Notifications.NotificationResponse) {
  const id = response.notification.request.identifier;
  const data = (response.notification.request.content.data ?? {}) as PushData;
  if (handled.has(id) || !data.teamId || !navigationRef.isReady()) return;
  handled.add(id);
  if (data.notificationId) {
    void api.PATCH("/notifications/{notificationId}", { params: { path: { notificationId: data.notificationId } }, body: { isRead: true } }).catch(() => undefined);
  }
  const target = notificationTarget(data.teamId, data);
  if (target?.screen === "Channel") navigationRef.navigate("Channel", target.params);
  else if (target?.screen === "Task") navigationRef.navigate("Task", target.params);
  else navigationRef.navigate("Team", { teamId: data.teamId });
}

export function usePushNotifications() {
  const userId = useAuth().user?.id;

  useEffect(() => onSignOut(forgetDevice), []);

  useEffect(() => {
    if (userId === undefined) return;
    registerForPush().catch((error) => console.warn("Push registration failed", error));
    const last = Notifications.getLastNotificationResponse();
    if (last) setTimeout(() => openFromPush(last), 300);
    const subscription = Notifications.addNotificationResponseReceivedListener(openFromPush);
    return () => subscription.remove();
  }, [userId]);
}
