import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:mapa_adoleser/presentation/ui/widgets/appbar/custom_app_bar.dart';
import 'package:mapa_adoleser/presentation/ui/widgets/drawer/custom_drawer.dart';
import 'package:mapa_adoleser/providers/auth_provider.dart';
import 'package:mapa_adoleser/providers/favorite_provider.dart';
import 'package:provider/provider.dart';

class FavoritesPage extends StatefulWidget {
  const FavoritesPage({super.key});

  @override
  State<FavoritesPage> createState() => _FavoritesPageState();
}

class _FavoritesPageState extends State<FavoritesPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final token = context.read<AuthProvider>().user?.accessToken;
      if (token != null) {
        context.read<FavoriteProvider>().loadFavorites(token);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final authProvider = context.watch<AuthProvider>();
    final token = authProvider.user?.accessToken;

    return Scaffold(
      appBar: CustomAppBar(isLoggedIn: authProvider.isLoggedIn),
      endDrawer: CustomDrawer(isLoggedIn: authProvider.isLoggedIn),
      body: token == null
          ? const Center(child: Text('Entre na sua conta para ver seus favoritos.'))
          : Consumer<FavoriteProvider>(
              builder: (context, favoriteProvider, _) {
                if (favoriteProvider.isLoading) {
                  return const Center(child: CircularProgressIndicator());
                }

                if (favoriteProvider.error != null &&
                    favoriteProvider.favorites.isEmpty) {
                  return Center(child: Text(favoriteProvider.error!));
                }

                if (favoriteProvider.favorites.isEmpty) {
                  return const Center(
                    child: Text('Você ainda não adicionou atividades aos favoritos.'),
                  );
                }

                return ListView.separated(
                  padding: const EdgeInsets.all(24),
                  itemCount: favoriteProvider.favorites.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 12),
                  itemBuilder: (context, index) {
                    final favorite = favoriteProvider.favorites[index];
                    final activity = favorite.activity;

                    return Card(
                      child: ListTile(
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 20,
                          vertical: 8,
                        ),
                        title: Text(activity.name),
                        subtitle: Text(
                          activity.instanceName.isNotEmpty
                              ? activity.instanceName
                              : activity.instanceAddress,
                        ),
                        onTap: () => context.go('/atividade/${activity.id}'),
                        trailing: IconButton(
                          tooltip: 'Remover dos favoritos',
                          icon: const Icon(Icons.favorite, color: Colors.red),
                          onPressed: () => favoriteProvider.removeFavorite(
                            favorite.id,
                            token,
                          ),
                        ),
                      ),
                    );
                  },
                );
              },
            ),
    );
  }
}
