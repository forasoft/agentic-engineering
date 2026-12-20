# MeetLite — acceptance criteria (v1.0)

MeetLite is a small browser video-call app. Rooms hold up to 4 people. Start it with `node server.js` (port from `PORT`, default 3000).

AC-01 Lobby validation. The Join button stays disabled until the display name has 1–32 visible characters (leading/trailing spaces don't count) and the room code matches `abc-defg-hij` (3-4-3 lowercase letters). A non-empty invalid room code shows "Invalid room code". A `?room=` URL parameter pre-fills the room code.
AC-02 Camera preview. After joining, the user's own tile shows their live camera video and the label "<name> (you)".
AC-03 Media blocked. If camera or microphone access is denied, the user stays in the lobby and sees "Camera or microphone is blocked".
AC-04 Two-way call. When two people join the same room, each sees the other's live video within 10 seconds, labelled with the other person's name, and the header reads "2 participants".
AC-05 Mute. Clicking Mute stops sending the user's microphone audio, changes the button to "Unmute" and shows a muted icon on the user's tile and on the other participants' view of that tile. Clicking Unmute reverses all of this.
AC-06 Camera off. Clicking "Stop video" stops sending video and shows the user's initials instead of video, locally and for the other participants. "Start video" reverses it.
AC-07 Chat. A message appears for everyone in the room as "<sender name>: <text>". Empty or whitespace-only messages are not sent. Messages longer than 500 characters are not sent and show "Message too long". Message text is shown as plain text, never interpreted as HTML.
AC-08 Leave. Clicking Leave turns the camera and microphone off, returns the user to the lobby with "You left the call". The others see the tile disappear, the participant count drop and a "<name> left" notice.
AC-09 Room limit. A fifth person trying to join a room with 4 participants stays in the lobby and sees "Room is full"; their camera is not left running.
AC-10 Call timer. The header shows the time since this user joined as mm:ss, starting at 00:00.
