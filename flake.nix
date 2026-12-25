{
  description = "Linux Cheat Manager with Bottles integration";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/release-26.11";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forSystems = nixpkgs.lib.genAttrs systems;
    in {
      packages = forSystems (system:
        let
          pkgs = import nixpkgs { inherit system; config.allowUnfree = true; };
          hasProton = system == "x86_64-linux";
          protontricks = import ./nix/protontricks.nix { inherit pkgs; };
          mkManager = withSteam: pkgs.python3Packages.buildPythonApplication {
            pname = "linux-cheat-manager";
            version = "0.1.0";
            pyproject = true;
            src = self;
            build-system = [ pkgs.python3Packages.setuptools ];
            dependencies = with pkgs.python3Packages; [ pyqt6 requests beautifulsoup4 ];
            makeWrapperArgs = [
              "--prefix" "QT_PLUGIN_PATH" ":" "${pkgs.qt6.qtbase}/${pkgs.qt6.qtbase.qtPluginPrefix}"
              "--prefix" "QT_PLUGIN_PATH" ":" "${pkgs.qt6.qtwayland}/${pkgs.qt6.qtbase.qtPluginPrefix}"
            ] ++ pkgs.lib.optionals withSteam [
              "--prefix" "PATH" ":" "${protontricks}/bin"
            ];
            nativeCheckInputs = [ pkgs.python3Packages.pytest ];
            checkPhase = ''
              runHook preCheck
              export QT_QPA_PLATFORM=offscreen
              export QT_PLUGIN_PATH="${pkgs.qt6.qtbase}/${pkgs.qt6.qtbase.qtPluginPrefix}"
              python -m pytest tests
              runHook postCheck
            '';
          };
        in {
          default = mkManager hasProton;
          bottles = mkManager false;
        } // pkgs.lib.optionalAttrs hasProton {
          steam = mkManager true;
        });
      devShells = forSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.mkShell {
            packages = [
              (pkgs.python3.withPackages (ps: with ps; [ pyqt6 requests beautifulsoup4 pytest setuptools ]))
              pkgs.ruff
            ];
            QT_PLUGIN_PATH = "${pkgs.qt6.qtbase}/${pkgs.qt6.qtbase.qtPluginPrefix}:${pkgs.qt6.qtwayland}/${pkgs.qt6.qtbase.qtPluginPrefix}";
          };
        });
      checks = forSystems (system: { package = self.packages.${system}.default; });
    };
}
