/**
 * Decorative asset icon. Always non-semantic: the surrounding label carries the
 * meaning, so `alt=""` + `aria-hidden` keep accessible names unchanged.
 */
export function Icon({ src, className = "h-4 w-4" }: { src: string; className?: string }) {
  return (
    <img src={src} alt="" aria-hidden="true" className={`shrink-0 object-contain ${className}`} />
  );
}
