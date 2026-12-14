# Auto-Playlist-from-liked-songs

The original .NET implementation uses [SpotifyAPI-NET](https://github.com/JohnnyCrazy/SpotifyAPI-NET):

```sh
dotnet add package SpotifyAPI.Web
dotnet add package SpotifyAPI.Web.Auth
```

Create a Spotify application and configure its credentials using the .NET application's settings. Treat any real credential values committed to source control as exposed and rotate them.

## Python / Azure Container Apps version

A separate Python 3.15 implementation is available in [`Python/`](Python/). It is designed for headless Azure Container Apps Jobs, uses environment-based settings, refreshes Spotify tokens directly, and supports mounted persistent cache storage. See the [Python runbook](Python/README.md) for local authorization, tests, Docker Hub publishing, and Azure setup.
