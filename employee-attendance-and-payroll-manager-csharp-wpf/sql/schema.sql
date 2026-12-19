-- SQL Server schema for SqlServerStore.
-- NOT TESTED: no SQL Server instance was available while building this project.

CREATE TABLE dbo.Employee (
    EmployeeId      NVARCHAR(20)  NOT NULL PRIMARY KEY,
    Name            NVARCHAR(100) NOT NULL,
    Department      NVARCHAR(50)  NOT NULL DEFAULT N'',
    Designation     NVARCHAR(80)  NOT NULL DEFAULT N'',
    PayType         TINYINT       NOT NULL,           -- 0 Monthly, 1 Hourly
    MonthlyBasic    DECIMAL(12,2) NOT NULL DEFAULT 0,
    HraRate         DECIMAL(5,4)  NOT NULL DEFAULT 0,
    FixedAllowance  DECIMAL(12,2) NOT NULL DEFAULT 0,
    HourlyRate      DECIMAL(10,2) NOT NULL DEFAULT 0,
    JoinDate        DATE          NOT NULL,
    IsActive        BIT           NOT NULL DEFAULT 1
);

CREATE TABLE dbo.Attendance (
    EmployeeId  NVARCHAR(20)  NOT NULL REFERENCES dbo.Employee (EmployeeId) ON DELETE CASCADE,
    WorkDate    DATE          NOT NULL,
    ClockIn     TIME(0)       NULL,
    ClockOut    TIME(0)       NULL,
    Leave       TINYINT       NOT NULL DEFAULT 0,     -- 0 None, 1 Paid, 2 Unpaid
    Note        NVARCHAR(200) NOT NULL DEFAULT N'',
    CONSTRAINT PK_Attendance PRIMARY KEY (EmployeeId, WorkDate),
    CONSTRAINT CK_Attendance_LeaveHasNoPunches CHECK (Leave = 0 OR (ClockIn IS NULL AND ClockOut IS NULL))
);

CREATE INDEX IX_Attendance_WorkDate ON dbo.Attendance (WorkDate) INCLUDE (ClockIn, ClockOut, Leave);
