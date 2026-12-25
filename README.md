<img src="docs/images/social.png" alt="My Financials: a private finance tracker for laptop and Android, shown with sample figures">

# My Financials

A private finance tracker for Bangladesh. It turns the payment texts from two banks and bKash into a clear monthly picture, on a Windows laptop and an Android phone, without sending anything online.

**[Try the live demo](https://sohanakbar.github.io/my-financials/)** (phone app, invented data)

![Android](https://img.shields.io/badge/Android-app-002244) ![Windows](https://img.shields.io/badge/Windows-laptop_app-002244) ![Python](https://img.shields.io/badge/Python-standard_library_only-0071bc) ![License](https://img.shields.io/badge/License-MIT-5b6b7d)

> Every figure, shop and account in the pictures and the demo is invented.

## Why I made it

I wanted to know where my money goes each month. Typing every payment into an app never lasts, and I didn't want to give a finance app my bank login. But banks and bKash already send a text for almost every payment. So this app reads those texts on the phone, sorts them, and asks me only about what it can't work out.

## What it does

| | |
|---|---|
| **Reads payment texts** | Standard Chartered, EBL and bKash messages become entries, sorted into 24 categories |
| **Catches what's missing** | It follows each account's balance from text to text, so a payment without a text shows up as a gap |
| **Avoids double counting** | Moving money between your own accounts, or withdrawing cash, isn't counted as spending |
| **Takes cash quickly** | One tap for common payments, then the amount |
| **Reads receipts** | A photo becomes a list of products, each in its own category, read on the phone itself |
| **Shows the month** | Spending against a usual month, a category donut, and a map from salary to spending |
| **Plans ahead** | Budgets, savings goals, regular bills and an estimate for the end of the month |

## On the laptop

![Laptop home page with sample figures](docs/images/laptop-home.jpg)

![Cash flow page with sample figures](docs/images/laptop-cash-flow.jpg)

## On the phone

| Home | Entries | Months | Cash payment |
|---|---|---|---|
| ![Phone home](docs/images/phone-home.jpg) | ![Phone entries](docs/images/phone-entries.jpg) | ![Phone months](docs/images/phone-months.jpg) | ![Cash payment](docs/images/phone-cash.jpg) |

## How it protects your data

- **No internet on the phone.** The app doesn't ask for the internet permission, so Android itself stops it from going online.
- **Only payment texts are used.** One-time codes, adverts and personal messages are dropped before they reach the app's screens.
- **Encrypted on the laptop.** Everything is in one file locked with AES-256-GCM. The key is protected by your password through scrypt.
- **Moved by cable.** Phone to laptop goes through a USB cable, in an encrypted file. There is no account and no cloud.

The encryption uses Windows' built-in cryptography, and a test checks it against a published example. The app hasn't had an independent security review.

## How it works

```mermaid
flowchart LR
  A[Payment texts] --> B[Phone app reads and sorts]
  C[Cash and receipts] --> B
  B -->|Encrypted file by USB| D[Laptop app]
  D --> E[Encrypted data file]
  D --> F[Charts, budgets and goals]
```

| Part | Built with |
|---|---|
| Phone app | One HTML and JavaScript page inside a small Java app, plus Google ML Kit for reading receipts on the phone |
| Laptop app | A local Python server using only the standard library, with HTML, CSS and JavaScript pages |
| Charts | Hand-written SVG, no chart library |

Both apps share the same categories and sorting rules (`app/web/app.js`), so they always agree.

## Try it

**Phone app:** open the [live demo](https://sohanakbar.github.io/my-financials/).

**Laptop app,** with invented data (Windows and Python 3):

```
git clone https://github.com/sohanakbar/my-financials.git
cd my-financials
python app/tests/demo.py work/demo
python app/main.py --data work/demo
```

The password for the sample data is `sample data only`.

**Tests:** `python app/tests/test_app.py`. One group needs a Java kit in `android-tools/`.

**Building the Android app** needs the Android build tools and a JDK in `android-tools/`, your own signing key in `phone/signing/`, and a copy of `private.example.json` named `private.json` with your account endings. Then run `python phone/build.py`.

Moving data from phone to laptop is explained in [HOW TO SYNC.md](HOW%20TO%20SYNC.md).

## Limits

- It understands the message formats of two banks and bKash. Other banks would need new rules in `phone/web/read.js`.
- It was made for one person's daily use, and is still being improved from that use.
- Receipts in Bangla can't be read yet. The app asks you to type those lines.

## How it was made

I set the problem and the rules, chose the designs, tested the apps on my own phone and laptop, and reported what was wrong until it worked. The code was written with [Claude Code](https://claude.com/claude-code).

## License

[MIT](LICENSE). The fonts are Inter, Poppins and Hind Siliguri, under the [SIL Open Font License](https://openfontlicense.org).
