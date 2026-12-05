"use client";

import { useEffect, useState } from "react";
import { animate, useMotionValue, useReducedMotion } from "motion/react";
import { MOTION_DURATION, MOTION_EASE } from "@/lib/motion";

interface AnimatedNumberProps {
  value: number;
  formatter: (value: number) => string;
  className?: string;
}

export function AnimatedNumber({
  value,
  formatter,
  className,
}: AnimatedNumberProps) {
  const prefersReducedMotion = useReducedMotion();
  const motionValue = useMotionValue(prefersReducedMotion ? value : 0);
  const [displayValue, setDisplayValue] = useState<string>(() =>
    formatter(prefersReducedMotion ? value : 0),
  );

  useEffect(() => {
    if (prefersReducedMotion) {
      motionValue.set(value);
      return;
    }

    const controls = animate(motionValue, value, {
      duration: MOTION_DURATION.countUp,
      ease: MOTION_EASE,
      onUpdate: (latest) => {
        setDisplayValue(formatter(latest));
      },
    });

    return () => {
      controls.stop();
    };
  }, [value, formatter, motionValue, prefersReducedMotion]);

  return (
    <span className={className}>
      {prefersReducedMotion ? formatter(value) : displayValue}
    </span>
  );
}
