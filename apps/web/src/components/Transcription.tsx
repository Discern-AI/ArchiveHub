/** Transcribed text with its gaps shown: [unread] couldn't be read, "word [?]" is a guess. */
const MARK = /(\[unread\]|\[\?\])/;

export function Transcription({ text }: { text: string }) {
  return (
    <>
      {text.split(MARK).map((part, i) =>
        part === "[unread]" ? (
          <mark
            key={i}
            title="This word couldn't be read"
            className="rounded bg-warning/15 px-0.5 text-warning"
          >
            [unread]
          </mark>
        ) : part === "[?]" ? (
          <mark
            key={i}
            title="The word before this is a best guess"
            className="rounded bg-tint px-0.5 font-semibold text-muted"
          >
            [?]
          </mark>
        ) : (
          part
        ),
      )}
    </>
  );
}
