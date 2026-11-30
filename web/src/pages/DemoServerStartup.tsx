import { useEffect, useState } from "react";

const estimatedSeconds = 30;

export function DemoServerStartup() {
  const [secondsLeft, setSecondsLeft] = useState(estimatedSeconds);

  useEffect(() => {
    const deadline = Date.now() + estimatedSeconds * 1000;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setSecondsLeft(remaining);
      if (remaining === 0) window.clearInterval(timer);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="demo-startup">
      <div className="demo-startup__status">
        <strong role="status">
          {secondsLeft > 0 ? "Demo server is starting" : "Still waiting for the demo server…"}
        </strong>
        {secondsLeft > 0 && <span role="timer" aria-label="Estimated time remaining">~{secondsLeft} s</span>}
      </div>
      {secondsLeft > 0 && (
        <progress aria-label="Estimated server startup progress" max={estimatedSeconds} value={estimatedSeconds - secondsLeft} />
      )}
    </div>
  );
}
