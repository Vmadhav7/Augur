// Decorative animated backdrop. The two `__side` layers tint the left/right of
// the page with the home/away team colours (via --home-tint / --away-tint set
// on the app root), so the canvas reflects the current matchup.
export default function Background() {
  return (
    <div className="bg" aria-hidden="true">
      <div className="bg__side bg__side--home" />
      <div className="bg__side bg__side--away" />
      <div className="bg__grid" />
      <div className="bg__blob bg__blob--teal" />
      <div className="bg__blob bg__blob--amber" />
      <div className="bg__blob bg__blob--deep" />
      <div className="bg__vignette" />
    </div>
  );
}
