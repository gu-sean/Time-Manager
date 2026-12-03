# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

## About the project

Time Manager (시간 관리 매니저) is a Windows desktop app that automatically records which apps and websites the user spends time on, classifies them as productive, unproductive or neutral, and shows daily and weekly reports. Records are stored and analyzed on the user's PC. The app is distributed as an Inno Setup installer on [GitHub Releases](https://github.com/gu-sean/Time-Manager/releases) and includes an uninstaller.

## What is signed

Only files built from this repository by the [GitHub Actions workflow](.github/workflows/build.yml) are signed:

- `TimeManager.exe`, the application
- `TimeManager-Setup-<version>.exe`, the installer

Third-party files bundled with the app (the Python runtime and libraries in `_internal\`) are not signed by this project.

Builds run on GitHub-hosted runners from a tagged commit (`v*`). The tag must match the version in `time_manager/__init__.py`.

## Team roles

| Role | Members |
|---|---|
| Authors | [gu-sean](https://github.com/gu-sean) |
| Reviewers | [gu-sean](https://github.com/gu-sean) |
| Approvers | [gu-sean](https://github.com/gu-sean) |

Every signing request is approved manually by an approver. All team members use multi-factor authentication for GitHub and SignPath.

## Privacy policy

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

The program connects to the network only when the user asks for it:

- **Update check**: when the user presses "업데이트 확인" (check for updates), it reads the latest release information from the GitHub API. When the user chooses to install, it downloads the installer from GitHub Releases.
- **External AI features (optional)**: by default the app uses only its built-in local classifier. Only after the user selects an external AI service (Anthropic, OpenAI or a server address the user enters) and enters their own API key, the app sends app and domain names with time totals to that service when the user runs an AI feature. Window titles and full web addresses are not sent. The user can preview exactly what will be sent.
- **Bug report**: opens a web form in the user's browser only when the user clicks it.

Activity records stay on the user's PC and are encrypted while the app is not running.

---

## 코드 서명 정책 (요약)

- 코드 서명은 [SignPath.io](https://about.signpath.io/)가 무료로 제공하고, 인증서는 [SignPath Foundation](https://signpath.org/)이 발급해요.
- 이 저장소의 코드를 GitHub Actions에서 빌드한 앱 실행 파일과 설치 파일만 서명해요. 서명할 때마다 관리자가 직접 승인해요.
- 앱은 사용자가 요청할 때만 네트워크를 써요: 업데이트 확인, 사용자가 켠 AI 기능, 문제 보고.
