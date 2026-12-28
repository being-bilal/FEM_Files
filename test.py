                else "twin_tunnel_soft_clay_D10_all_spacings_zones.gxx")
    output = (args.output or Path(__file__).resolve().parent / filename).resolve()
    if output.suffix.lower() != ".gxx":
        parser.error("--output must end in .gxx")
    if args.export_only and args.build_only:
        parser.error("--export-only and --build-only cannot be combined.")
    if args.export_only and not output.is_file():
        parser.error(f"Solved project not found: {output}")
    if not args.export_only and output.exists():
        parser.error(f"Output already exists: {output}. Choose another --output.")
    if not output.parent.is_dir():
        parser.error(f"Output directory does not exist: {output.parent}")

    # Imported here so the pure-Python geometry checks can be run separately.
    from OptumGX import GX

    gx = GX()
    if args.export_only:
        gx.open_project(file_path=str(output))
        project = gx.get_current_project()
        export_horseshoe_csv(project.get_models_and_stages(), output)
        return

    project, models = build_project(gx, output.stem, args.baseline_only)

    print(f"Created {len(models)} linked models:")
    for i, model in enumerate(models, 1):
        print(f"{i:02d}. {model.name}")

    # Save before solving so even a solver error leaves a reviewable project.
    gx.save_project(file_path=str(output))
    print(f"Saved project: {output}")
    if not args.build_only:
        project.run_analysis()
        gx.save_project(file_path=str(output))
        print(f"Finished analysis and saved project: {output}")
        export_horseshoe_csv(models, output)


if __name__ == "__main__":
    main()
