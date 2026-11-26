import { FlagList } from "../components/FlagList";

export function FlagsPage() {
  return (
    <FlagList
      title="Flags"
      description="All current flags raised by the analytical rules, across every review state."
      endpoint="/flags"
      exportPath="/reports/flags.csv"
      exportName="ushurulens-flags.csv"
    />
  );
}
