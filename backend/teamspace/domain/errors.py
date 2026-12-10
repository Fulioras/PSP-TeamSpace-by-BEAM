from typing import Any


class DomainError(Exception):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Request is not valid."

    def __init__(self, message: str | None = None, *, details: list[dict[str, str]] | None = None,
                 extra: dict[str, Any] | None = None, retry_after: int | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.details = details
        self.extra = extra or {}
        self.retry_after = retry_after


def _error(name: str, status: int, code: str, message: str) -> type[DomainError]:
    return type(name, (DomainError,), {"status": status, "code": code, "message": message})


class ValidationFailed(DomainError):
    def __init__(self, field: str, issue: str) -> None:
        super().__init__(details=[{"field": field, "issue": issue}])


InvalidCursor = _error("InvalidCursor", 400, "INVALID_CURSOR", "Cursor is not valid.")
InvalidVerificationToken = _error("InvalidVerificationToken", 400, "INVALID_VERIFICATION_TOKEN", "Verification link is not valid.")
Unauthorized = _error("Unauthorized", 401, "UNAUTHORIZED", "Not authenticated.")
TokenExpired = _error("TokenExpired", 401, "TOKEN_EXPIRED", "Access token expired.")
InvalidCredentials = _error("InvalidCredentials", 401, "INVALID_CREDENTIALS", "Wrong email or password.")
InvalidRefreshToken = _error("InvalidRefreshToken", 401, "INVALID_REFRESH_TOKEN", "Refresh token is not valid.")
Forbidden = _error("Forbidden", 403, "FORBIDDEN", "Your role does not allow this action.")
EmailNotVerified = _error("EmailNotVerified", 403, "EMAIL_NOT_VERIFIED", "Email is not verified yet.")
TeamNotFound = _error("TeamNotFound", 404, "TEAM_NOT_FOUND", "Team not found.")
ChannelNotFound = _error("ChannelNotFound", 404, "CHANNEL_NOT_FOUND", "Channel not found.")
MessageNotFound = _error("MessageNotFound", 404, "MESSAGE_NOT_FOUND", "Message not found.")
MemberNotFound = _error("MemberNotFound", 404, "MEMBER_NOT_FOUND", "Member not found.")
TaskNotFound = _error("TaskNotFound", 404, "TASK_NOT_FOUND", "Task not found.")
InviteNotFound = _error("InviteNotFound", 404, "INVITE_NOT_FOUND", "This invite is not valid.")
ReactionNotFound = _error("ReactionNotFound", 404, "REACTION_NOT_FOUND", "Reaction not found.")
PinNotFound = _error("PinNotFound", 404, "PIN_NOT_FOUND", "Pin not found.")
DeviceNotFound = _error("DeviceNotFound", 404, "DEVICE_NOT_FOUND", "Device not found.")
NotificationNotFound = _error("NotificationNotFound", 404, "NOTIFICATION_NOT_FOUND", "Notification not found.")
EmailTaken = _error("EmailTaken", 409, "EMAIL_TAKEN", "Email is already registered.")
TagTaken = _error("TagTaken", 409, "TAG_TAKEN", "Tag is already taken.")
# Internal: a concurrent request with the same clientMessageId won; the service answers with that message.
DuplicateClientMessage = _error("DuplicateClientMessage", 409, "DUPLICATE_CLIENT_MESSAGE", "Message was already sent.")
AlreadyMember = _error("AlreadyMember", 409, "ALREADY_MEMBER", "You are already a member of this team.")
OwnerCannotLeave = _error("OwnerCannotLeave", 409, "OWNER_CANNOT_LEAVE", "Transfer ownership first.")
TargetNotAdmin = _error("TargetNotAdmin", 409, "TARGET_NOT_ADMIN", "Ownership can only go to an Admin.")
OwnerActive = _error("OwnerActive", 409, "OWNER_ACTIVE", "The Owner was active in the last 30 days.")
TaskAlreadyDone = _error("TaskAlreadyDone", 409, "TASK_ALREADY_DONE", "The task is done.")
TaskAlreadyAssigned = _error("TaskAlreadyAssigned", 409, "TASK_ALREADY_ASSIGNED", "The task already has an assignee.")
InvalidStatusTransition = _error("InvalidStatusTransition", 409, "INVALID_STATUS_TRANSITION", "This status change is not allowed.")
ChannelNameTaken = _error("ChannelNameTaken", 409, "CHANNEL_NAME_TAKEN", "A channel with this name already exists.")
ChannelProtected = _error("ChannelProtected", 409, "CHANNEL_PROTECTED", "#general cannot be changed.")
ChannelNotPrivate = _error("ChannelNotPrivate", 409, "CHANNEL_NOT_PRIVATE", "The channel is not private.")
AlreadyChannelMember = _error("AlreadyChannelMember", 409, "ALREADY_CHANNEL_MEMBER", "The user is already a channel member.")
MessageDeleted = _error("MessageDeleted", 409, "MESSAGE_DELETED", "The message is deleted.")
ParentMessageDeleted = _error("ParentMessageDeleted", 409, "PARENT_MESSAGE_DELETED", "The original message is deleted.")
EditLimitReached = _error("EditLimitReached", 409, "EDIT_LIMIT_REACHED", "The message was edited 5 times.")
AlreadyReacted = _error("AlreadyReacted", 409, "ALREADY_REACTED", "You already reacted with this emoji.")
ReactionLimitReached = _error("ReactionLimitReached", 409, "REACTION_LIMIT_REACHED", "A message can have at most 20 different emoji.")
AlreadyPinned = _error("AlreadyPinned", 409, "ALREADY_PINNED", "The message is already pinned.")
PinLimitReached = _error("PinLimitReached", 409, "PIN_LIMIT_REACHED", "A channel can have at most 50 pins.")
InviteExpired = _error("InviteExpired", 410, "INVITE_EXPIRED", "This invite has expired, ask for a new one.")
VerificationTokenExpired = _error("VerificationTokenExpired", 410, "VERIFICATION_TOKEN_EXPIRED", "Verification link expired.")
TooManyRequests = _error("TooManyRequests", 429, "TOO_MANY_REQUESTS", "Too many attempts, try again later.")
