export type FunnelVideoSlotConfig = {
  id: string;
  src?: string;
  poster?: string;
  title: string;
  duration: string;
  caption: string;
  chapterBullets: string[];
};

export const funnelMedia = {
  heroOverview: {
    id: "heroOverview",
    title: "Watch how DealFlow works in 3 minutes",
    duration: "3:00",
    caption: "Faceless product walkthrough. Drop the video URL in funnelMedia.ts when the cut is ready.",
    chapterBullets: [
      "See where cash and leads are leaking",
      "Watch DealFlow prepare the fix",
      "Approve the work before anything goes out",
    ],
  },
  useCaseDemo: [
    {
      id: "leak",
      title: "Finding a $48K leak",
      duration: "1:40",
      caption: "Faceless demo: unsold estimates sitting past follow-up.",
      chapterBullets: [
        "The cash sitting in unsold estimates",
        "Why more ad spend is the wrong first move",
        "The follow-up fix, waiting on your yes",
      ],
    },
    {
      id: "alert",
      title: "Proactive daily alert",
      duration: "1:15",
      caption: "Faceless demo: DealFlow reaches out when collections drop.",
      chapterBullets: [
        "Morning check of cash collected",
        "A text when real money moved",
        "Silence when nothing changed",
      ],
    },
    {
      id: "approve",
      title: "Approving a real fix",
      duration: "1:25",
      caption: "Faceless demo: the owner reviews scope, then says yes.",
      chapterBullets: [
        "The proposed fix, in plain English",
        "What will and will not be touched",
        "The result checked against cash collected",
      ],
    },
  ],
  priceJustification: {
    id: "priceJustification",
    title: "Why $1,000/month is priced on leverage",
    duration: "2:10",
    caption: "Faceless breakdown of the membership math. Drop the video URL in funnelMedia.ts when ready.",
    chapterBullets: [
      "What a senior hire costs before benefits",
      "What $12,000 a year actually buys",
      "Why one fixed leak can cover the membership",
    ],
  },
} as const satisfies {
  heroOverview: FunnelVideoSlotConfig;
  useCaseDemo: readonly FunnelVideoSlotConfig[];
  priceJustification: FunnelVideoSlotConfig;
};
