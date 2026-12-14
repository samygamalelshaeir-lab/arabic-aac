# Arabic AAC board

I made this for people who understand everything and can't say anything.

Someone who can't speak ends up waiting for the people around them to guess what they want. This gives them the words back. They pick a phrase on the screen, the app says it out loud with a recorded voice. That is the whole idea.

I wrote the phrases in Egyptian Arabic, not formal Arabic, because that is what people actually say at home. Most AAC software is built for English first and Arabic is added later, and what comes out sounds like a news reader reading a book.

## How you control it

Four ways, because one way does not fit everyone.

- Mouse. The pointer rests on a phrase, a ring fills up, the phrase is selected. Then you confirm. That second step exists so a shaky hand or a turned head does not become speech.
- Hand. The laptop camera watches your hand and the index finger is the pointer.
- Head. A small tilt moves the pointer. For someone who cannot use their hands.
- Eye. The hardest one. The camera estimates where you are looking. It is experimental and the app says so. A laptop camera is not an eye tracker, and light, glasses and head movement all affect it.

Whichever one you pick is saved, so you set it once and forget it.

## The board

Ten phrases on the first screen, all urgent or used every day: yes, no, I want water, I am in pain, I need help, I need the bathroom, thank you, I am fine, I want a doctor, call someone.

Ten only. Every extra phrase on that screen makes the urgent ones slower to reach.

A second screen has five categories with eight phrases each, and an Arabic keyboard for anything that is not there.

## What I actually tested

- Selection, confirm and cancel: 19 automated tests, all passing.
- Arabic letters and the right to left layout, checked at small screen sizes.
- 30 audio files checked one by one: every file different, every file matched to the right phrase.
- Settings saved, closed, opened again, still there.
- The camera models load and run.

## What I have not tested

- No real person has used it yet.
- No Windows build. There is a GitHub Actions workflow here that builds the exe on a Windows runner, but it has not been run, so there is no ArabicAAC.exe in this repo and no release.
- Eye accuracy has not been measured on a real laptop camera. I am not going to put a number on it.
- The Windows voice for typed text has not been tried.

The camera footage in the video is simulated, and it is labelled that way on screen.

## Running it

Python 3.11 64-bit on Windows:

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

For the exe, see BUILD-WINDOWS.md.
