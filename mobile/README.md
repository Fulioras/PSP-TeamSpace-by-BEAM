# TeamSpace mobile

Native app for Android and iOS built with React Native (Expo) and TypeScript. It talks to the same REST API and WebSocket as the web client and has the same features, except team settings (roles, invites, ownership), which stay on the web as the specification requires.

## Features

- Registration, email confirmation (link opened on the phone, `teamspace://verify-email?token=…`, or pasted), login and logout; the refresh token is kept in the device's secure storage
- Team list, create a team, join with an invite code
- Channels with unread badges, NEW divider, day separators, history paging and typing indicators
- Messages: send (idempotent retry with `clientMessageId`), reply with quote, edit (at most 5 times), delete, emoji reactions (long press a chip to see who reacted), pins, `@tag` and `@channel` mentions with suggestions
- Notifications tab with unread badge, mark as read, mark all as read
- Message search in the team or one channel
- Task board by status with the full workflow (take, start, submit, approve, return with comment, assign, unassign, edit, delete)
- Personal calendar of your own tasks by due date
- Members with online status and availability; profile with display name, availability and date/time preferences
- Push notifications for mentions, replies and task updates while the app is closed or in the background; tapping one opens the message or the task

## Run

Requirements: Node 22+, the backend running (see the main README), and the Expo Go app or a development build on a phone or simulator.

```bash
cd mobile
npm install
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000/api/v1 npm start
```

A phone cannot reach `localhost` of your computer, so set `EXPO_PUBLIC_API_URL` to the computer's address on the local network (the iOS simulator can use `http://localhost:8000/api/v1`, the Android emulator `http://10.0.2.2:8000/api/v1`). Start the backend with `--host 0.0.0.0` so other devices can reach it.

## Push notifications

The app registers an Expo push token with `POST /devices`; the backend sends pushes through the Expo push service, which delivers them with FCM (Android) and APNs (iOS).

1. Create an EAS project (`npx eas init`) and set its id as `EXPO_PUBLIC_EAS_PROJECT_ID` (or `extra.eas.projectId` in `app.json`). Without it the app works but does not register for push.
2. Run the backend with `PUSH_BACKEND=expo`. With the default `console` pushes are only written to the backend log.
3. Push tokens are only issued on a real device, not on a simulator.

The server pushes only to users with no open WebSocket connection, so a user with the app in the foreground or the web client open gets no push. Logging out deletes the device's token.

## Checks

```bash
npm run typecheck
```

After changing `openapi.yaml`, regenerate the client types with `npm run generate:api`.

## Layout

- `src/api` typed API client (generated from `openapi.yaml`), token refresh
- `src/auth` session state, login and logout
- `src/realtime` WebSocket connection (Bearer header, closed in the background), event handling, typing indicators
- `src/push` push registration and opening the target of a tapped push
- `src/screens` screens, grouped by feature; `src/components` shared UI
