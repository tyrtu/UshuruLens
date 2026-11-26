import { FlagList } from "../components/FlagList";

export function ReviewQueuePage() {
  return (
    <FlagList
      title="Review Queue"
      description="Flags awaiting human review. Defaults to OPEN and IN_REVIEW items."
      endpoint="/review-queue"
      exportPath="/reports/reviews.csv"
      exportName="ushurulens-reviews.csv"
    />
  );
}
