export default function ProtectedComplianceConsole() {
  return (
    <section
      aria-labelledby="compliance-console-heading"
      className="border-t border-line pt-4"
    >
      <h2
        className="font-medium text-forest"
        id="compliance-console-heading"
      >
        Protected compliance console
      </h2>
      <p className="mt-1 text-sm leading-6 text-muted">
        UI area scaffold only. Backend authentication and authorization are not
        implemented; this is not a protected console.
      </p>
    </section>
  );
}
