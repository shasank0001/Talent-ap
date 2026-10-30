/** Render the policy's **bold** markup as <strong>; everything else stays plain text. */
export function PolicyText({ text }: { text: string }) {
  return (
    <p>
      {text
        .split("**")
        .map((part, index) =>
          index % 2 ? <strong key={index}>{part}</strong> : <span key={index}>{part}</span>,
        )}
    </p>
  );
}
