import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Transcription } from "./Transcription";

describe("Transcription", () => {
  it("marks words that couldn't be read apart from best guesses, changing nothing", () => {
    const text = "To [unread] Example [?], 1871";
    const { container } = render(<Transcription text={text} />);
    expect(container.textContent).toBe(text);
    expect(screen.getByTitle("This word couldn't be read")).toHaveTextContent("[unread]");
    expect(screen.getByTitle("The word before this is a best guess")).toHaveTextContent("[?]");
  });
});
