// Suggestions use official dev questions or invented phrasings, never test questions.
const SUGGESTIONS = [
  "65W charger dikhao",
  "king size cotton bedsheet sabse sasti jo stock me ho",
  "free delivery kitne ke order pe milti hai",
  "kuch accha gift chahiye 1000 ke andar",
];

export function EmptyState({ onPick }: { onPick: (text: string) => void }) {
  return (
    <section className="empty">
      <h1>
        Ask for anything
        <br />
        on Saffron's shelves.
      </h1>
      <p className="muted">
        English or Hinglish. Prices and policies come straight from the store's own records.
      </p>
      <ul className="suggestions">
        {SUGGESTIONS.map((text) => (
          <li key={text}>
            <button type="button" onClick={() => onPick(text)}>
              {text}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
