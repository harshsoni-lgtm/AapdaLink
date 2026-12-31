const MODULES = [
  ["Community reporting", "Residents report landslides, floods and road blocks with a map location."],
  ["Risk priority", "A transparent, rule-based score helps officers decide what to check first."],
  ["District alerts", "Warnings in English and Hindi, with in-app acknowledgement."],
  ["Shelters", "See capacity and find the nearest shelter with space."],
  ["Rescue coordination", "Assign teams to verified incidents and follow their progress."],
];

export default function Landing({ onStart }: { onStart: () => void }) {
  return (
    <div className="space-y-10">
      <section className="rounded-2xl bg-[#10254d] px-6 py-14 text-center text-white">
        <h2 className="text-4xl font-bold">AapdaLink</h2>
        <p className="mt-3 text-lg">Connecting Intelligence, Communities and Emergency Response.</p>
        <p className="mx-auto mt-2 max-w-xl opacity-80">A demonstration platform for landslide and multi-hazard response in North-East India.</p>
        <button className="btn mt-6 !bg-[#c81e1e]" onClick={onStart}>Sign in to report an incident</button>
      </section>
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {MODULES.map(([title, text], i) => (
          <div key={title} className="card">
            <p className="muted">0{i + 1}</p><h3 className="font-semibold">{title}</h3><p className="muted">{text}</p>
          </div>
        ))}
      </section>
      <section className="card text-center">
        <h3 className="font-semibold">How it works</h3>
        <p className="mt-2">Report → Verify and prioritise → Alert → Shelter → Rescue</p>
      </section>
      <footer className="muted text-center">Not affiliated with any government body. In an emergency in India, call 112.</footer>
    </div>
  );
}
