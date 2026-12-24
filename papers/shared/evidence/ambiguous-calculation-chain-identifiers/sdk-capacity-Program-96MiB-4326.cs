using System.Diagnostics;
using System.Text.Json;
using DocumentFormat.OpenXml;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;

if (args.Length != 2)
{
    Console.Error.WriteLine("Usage: SchemaAudit <input-plan.json> <output.json>");
    return 2;
}

var plan = JsonSerializer.Deserialize<List<InputDocument>>(File.ReadAllText(args[0]))
    ?? throw new InvalidDataException("Input plan is null.");
var results = new List<DocumentAudit>();
foreach (var input in plan)
{
    results.Add(InspectDocument(input));
}

File.WriteAllText(args[1], JsonSerializer.Serialize(results,
    new JsonSerializerOptions { WriteIndented = true }));
Console.WriteLine(JsonSerializer.Serialize(new
{
    documents = results.Count,
    states = results.GroupBy(result => result.State)
        .ToDictionary(group => group.Key, group => group.Count()),
    scope = "Read-only SDK schema and semantic diagnostics; no Excel opening or visual result."
}));
return 0;

static DocumentAudit InspectDocument(InputDocument input)
{
    var stopwatch = Stopwatch.StartNew();
    var issues = new List<ValidationIssue>();
    const int errorLimit = 200;
    try
    {
        var settings = new OpenSettings
        {
            AutoSave = false,
            MaxCharactersInPart = 96L * 1024 * 1024
        };
        using var document = SpreadsheetDocument.Open(input.Path, false, settings);
        var validator = new OpenXmlValidator(FileFormatVersions.Microsoft365)
        {
            MaxNumberOfErrors = errorLimit
        };
        using var cancellation = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        foreach (var error in validator.Validate(document, cancellation.Token))
        {
            issues.Add(new ValidationIssue(
                error.Id,
                error.ErrorType.ToString(),
                error.Description,
                error.Part?.Uri.ToString(),
                error.Path?.XPath,
                error.Node?.LocalName,
                error.Node?.NamespaceUri));
        }
        return new DocumentAudit(input.Label, input.Role, input.Path,
            issues.Count == 0 ? "no_errors_in_checked_scope" : "schema_errors_reported",
            issues.Count >= errorLimit, issues, null, null, stopwatch.Elapsed.TotalSeconds);
    }
    catch (Exception error)
    {
        return new DocumentAudit(input.Label, input.Role, input.Path,
            "sdk_processing_failed", issues.Count >= errorLimit, issues,
            error.GetType().FullName, error.Message, stopwatch.Elapsed.TotalSeconds);
    }
}

internal sealed record InputDocument(string Label, string Role, string Path);
internal sealed record ValidationIssue(string Id, string Type, string Description,
    string? Part, string? XPath, string? Node, string? Namespace);
internal sealed record DocumentAudit(string Label, string Role, string Path,
    string State, bool ErrorLimitReached, List<ValidationIssue> Issues,
    string? ExceptionType, string? ExceptionMessage, double ElapsedSeconds);
