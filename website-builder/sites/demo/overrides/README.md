# Local overrides

Drop a file here named after a shared section component to replace it for
this site only, e.g. `BentoShowcaseGrid.tsx`. Default-export a component
that accepts `SectionComponentProps` from `@wsb/blocks`:

```tsx
import type { SectionComponentProps } from "@wsb/blocks";
import { BentoShowcaseGrid } from "@wsb/blocks";

export default function MyBento(props: SectionComponentProps) {
  return <BentoShowcaseGrid {...props} />; // wrap, restyle or replace
}
```

Known names: ShaderHeroStage, EditorialSplitBand, BentoShowcaseGrid,
MotionFeatureStrip, InteractiveSpotlightStage, MinimalFooterCTA.
Anything else is ignored with a console warning. Nothing in packages/ changes.
