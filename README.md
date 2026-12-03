# Parallel Password Cracking Benchmark: Java vs. C# (Master/Worker vs. Fork/Join)

Empirical performance evaluation comparing **Sequential**, **Master/Worker**, and **Fork/Join** parallelization patterns implemented in **Java** and **C#** across heterogeneous multi-core architectures (Desktop vs. Laptop) for SHA-256 brute-force password recovery.

---

## Repository Structure

```text
PasswordCracker/
├── PasswordCracker_Java/       # Java implementations (Sequential, MasterWorker, ForkJoin, BenchmarkRunner)
├── PasswordCracker_CSharp/     # C# implementations
├── Dados/                      # Raw (990 rows/file) and summary (33 rows/file) CSV datasets
├── analysis_output/            # Generated statistical tables and figures
├── paper/                      # Final report
├── analyze_results.py          # Reproducible statistical testing & plotting pipeline
├── requirements.txt            # Python dependencies for data analysis
└── README.md                   # Reproduction guide
```

## Running the Benchmarks
Note: To minimize OS scheduling noise and background interference, close unnecessary applications, plug laptops into power, and run directly from a terminal.

Replce *Desktop* with *Laptop* depending on the machine.

### Java
```code
cd PasswordCracker_Java
javac -d out PasswordCracker_Java/*.java
java -cp out PasswordCracker_Java.Main Desktop
```

### C#
```code
cd PasswordCracker_CSharp
dotnet run -c Release --project PasswordCracker_CSharp -- Desktop
```

## Reproducing Statistical Analysis And Figures

```code
python -m pip install -r requirements.txt
python analyze_results.py
```