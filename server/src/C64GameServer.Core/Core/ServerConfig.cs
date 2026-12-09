using System.Text.Json;
using System.Text.Json.Serialization;

namespace C64GameServer.Core;

/// <summary>server.json</summary>
public sealed class ServerConfig
{
    public int GamePort { get; set; } = 6465;
    public int DashboardPort { get; set; } = 8080;
    public int MaxClients { get; set; } = 32;

    /// <summary>A client the server hears nothing from for this long is gone.</summary>
    public double IdleTimeoutSeconds { get; set; } = 10;

    public double ChallengeTimeoutSeconds { get; set; } = 30;
    public int ChallengeResendMs { get; set; } = 500;
    public double StartTimeoutSeconds { get; set; } = 10;
    public int StartResendMs { get; set; } = 250;

    /// <summary>After a decline or a challenge timeout the same players are not paired again for this long.</summary>
    public double DeclineCooldownSeconds { get; set; } = 60;

    public int LobbyIntervalMs { get; set; } = 2000;

    /// <summary>
    /// false (default): the players choose their opponent in the lobby (INVITE).
    /// true: the server pairs waiting players by itself (the first version of the protocol).
    /// </summary>
    public bool AutoPair { get; set; }

    /// <summary>Older form of games[].bots: bots for the game BotGame. Prefer the "bots" list of each game.</summary>
    public List<string> Bots { get; set; } = [];

    /// <summary>Game of the bots in the top level "bots" list.</summary>
    public byte BotGame { get; set; } = 1;
    public int PingIntervalMs { get; set; } = 2000;

    public string LogFile { get; set; } = "server.log";

    /// <summary>TCP port for C64s with a WiC64 (no UDP in its firmware); 0 = off.</summary>
    public int TcpPort { get; set; } = 6466;

    /// <summary>
    /// Raw Ethernet clients (RR-Net in VICE): the network interface to capture on with pcap (Npcap on
    /// Windows, libpcap on Linux); empty = off. Run the server with --list-interfaces to see the names.
    /// </summary>
    public string PcapInterface { get; set; } = "";

    /// <summary>The server's own MAC address on the raw Ethernet side (locally administered).</summary>
    public string PcapMac { get; set; } = "02:BB:4C:41:4E:01";

    /// <summary>
    /// The addresses the banner and the dashboard show as "C64s connect to"; empty = the machine's own.
    /// Set it when the server cannot see the address the C64s use, e.g. in Docker with a bridge
    /// network (the environment variable C64GS_ADDRESSES, comma separated, overrides it).
    /// </summary>
    public List<string> Addresses { get; set; } = [];

    public List<GameConfig> Games { get; set; } =
    [
        new GameConfig { Id = 1, Name = "Wizard of Wor", Module = "wizardofwor", Version = 1,
            Bots = ["WORLUK", "GARWOR", "THORWOR"] },
        new GameConfig { Id = 3, Name = "Bubble Bobble", Module = "bubblebobble", Version = 1,
            Bots = ["BUBBLUN", "BOBBLUN"],
            Settings = new() { ["inputDelay"] = 2, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 10, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 4, Name = "Exploding Fist", Module = "lockstep", Version = 1,
            Bots = ["BRUCE", "CHUCK"],
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 5, Name = "Pitstop II", Module = "lockstep", Version = 1,
            Bots = ["TURBO", "CHICANE"],
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 6, Name = "M.U.L.E.", Module = "lockstep", Version = 1, MinPlayers = 1, MaxPlayers = 4, Tables = true,
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 7, Name = "Archon", Module = "lockstep", Version = 1,
            Bots = ["WIZARD", "SORCERER"],
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 8, Name = "Spy vs Spy", Module = "lockstep", Version = 1, MinPlayers = 1, MaxPlayers = 2, Tables = true,
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 9, Name = "Nebula Kart", Module = "lockstep", Version = 1, MinPlayers = 1, MaxPlayers = 4, Tables = true,
            Settings = new() { ["inputDelay"] = 3, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 10, Name = "Mijnmol", Module = "lockstep", Version = 1, MinPlayers = 1, MaxPlayers = 8, Tables = true,
            Settings = new() { ["inputDelay"] = 2, ["inputDelayWiC64"] = 4, ["inputTimeoutSeconds"] = 20, ["loadTimeoutSeconds"] = 1800 } },
        new GameConfig { Id = 2, Name = "Relay demo", Module = "relay", Version = 1, MinPlayers = 2, MaxPlayers = 4 },
    ];

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
    };

    public static ServerConfig Load(string path)
    {
        if (!File.Exists(path))
        {
            var fresh = new ServerConfig();
            File.WriteAllText(path, JsonSerializer.Serialize(fresh, JsonOptions));
            return fresh;
        }
        return JsonSerializer.Deserialize<ServerConfig>(File.ReadAllText(path), JsonOptions) ?? new ServerConfig();
    }
}

public sealed class GameConfig
{
    public byte Id { get; set; }
    public string Name { get; set; } = "";

    /// <summary>"wizardofwor" or "relay" (transparent relay, needs no code).</summary>
    public string Module { get; set; } = "relay";

    public byte Version { get; set; } = 1;
    public int MinPlayers { get; set; } = 2;
    public int MaxPlayers { get; set; } = 2;

    /// <summary>Tables instead of invitations: a host opens a table (with an option, e.g. the level),
    /// up to MaxPlayers sit down, the host starts (also alone: the game plays the empty seats).</summary>
    public bool Tables { get; set; }

    /// <summary>Built-in bots for this game: they show up in its lobby and accept every challenge,
    /// so a player always finds an opponent. A bot plays random moves (see Bots/BotClient.cs).</summary>
    public List<string> Bots { get; set; } = [];

    /// <summary>Module settings, e.g. inputDelay / tickRate for Wizard of Wor.</summary>
    public Dictionary<string, int> Settings { get; set; } = new() { ["inputDelay"] = 4, ["tickRate"] = 60, ["inputTimeoutSeconds"] = 10 };
}
