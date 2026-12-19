using System.Collections.ObjectModel;
using System.IO;
using Payroll.Core.Export;
using Payroll.Core.Models;
using Payroll.Core.Payroll;
using Payroll.Wpf.Mvvm;
using Payroll.Wpf.Services;

namespace Payroll.Wpf.ViewModels;

public sealed class PayrollViewModel : ObservableObject
{
    private readonly PayrollService _service;
    private readonly IDialogService _dialogs;
    private PayPeriod _period;
    private PayrollRun? _run;
    private Payslip? _selected;

    public PayrollViewModel(PayrollService service, IDialogService dialogs)
    {
        _service = service;
        _dialogs = dialogs;
        _period = Periods.Count > 1 ? Periods[1] : Periods[0]; // last full month
        RunCommand = new RelayCommand(Run);
        ExportExcelCommand = new RelayCommand(() => Export("xlsx"), () => _run is not null);
        ExportCsvCommand = new RelayCommand(() => Export("csv"), () => _run is not null);
        ExportPdfCommand = new RelayCommand(() => Export("pdf"), () => _run is not null);
        PayslipPdfCommand = new RelayCommand(SelectedPayslipPdf, () => Selected is not null);
        Run();
    }

    public IReadOnlyList<PayPeriod> Periods { get; } = PeriodChoices.Recent();
    public ObservableCollection<Payslip> Payslips { get; } = new();

    public RelayCommand RunCommand { get; }
    public RelayCommand ExportExcelCommand { get; }
    public RelayCommand ExportCsvCommand { get; }
    public RelayCommand ExportPdfCommand { get; }
    public RelayCommand PayslipPdfCommand { get; }

    public PayPeriod Period
    {
        get => _period;
        set { if (Set(ref _period, value)) Run(); }
    }

    public Payslip? Selected
    {
        get => _selected;
        set => Set(ref _selected, value);
    }

    public decimal TotalGross => _run?.TotalGross ?? 0;
    public decimal TotalDeductions => _run?.TotalDeductions ?? 0;
    public decimal TotalNet => _run?.TotalNet ?? 0;
    public decimal TotalOvertime => _run?.TotalOvertime ?? 0;

    public void Run()
    {
        _run = _service.Run(Period);
        Payslips.Clear();
        foreach (var p in _run.Payslips) Payslips.Add(p);
        Selected = Payslips.FirstOrDefault();
        OnPropertyChanged(nameof(TotalGross));
        OnPropertyChanged(nameof(TotalDeductions));
        OnPropertyChanged(nameof(TotalNet));
        OnPropertyChanged(nameof(TotalOvertime));
    }

    private void Export(string format)
    {
        if (_run is null) return;
        var (name, filter) = format switch
        {
            "xlsx" => ($"payroll-{Period}.xlsx", "Excel workbook (*.xlsx)|*.xlsx"),
            "csv" => ($"payroll-{Period}.csv", "CSV (*.csv)|*.csv"),
            _ => ($"payslips-{Period}.pdf", "PDF (*.pdf)|*.pdf"),
        };
        var path = _dialogs.SaveFile("Export payroll", name, filter);
        if (path is null) return;
        try
        {
            switch (format)
            {
                case "xlsx": PayrollReports.WriteXlsx(_run, path); break;
                case "csv": PayrollReports.WriteCsv(_run, path); break;
                default: PayslipPdf.Save(_run.Payslips, path); break;
            }
            _dialogs.Info($"Saved {path}");
        }
        catch (IOException ex)
        {
            _dialogs.Error($"Could not save the file: {ex.Message}");
        }
    }

    private void SelectedPayslipPdf()
    {
        if (Selected is null) return;
        var path = _dialogs.SaveFile("Save payslip", $"payslip-{Selected.Employee.Id}-{Period}.pdf", "PDF (*.pdf)|*.pdf");
        if (path is null) return;
        PayslipPdf.Save(new[] { Selected }, path);
        _dialogs.Info($"Saved {path}");
    }
}
